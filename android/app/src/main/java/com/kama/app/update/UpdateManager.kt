package com.kama.app.update

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import com.kama.app.BuildConfig
import com.kama.app.data.model.GitHubReleaseInfo
import com.kama.app.data.remote.KamaApiClient
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.security.MessageDigest

sealed class UpdateCheckResult {
    data class UpdateAvailable(val release: GitHubReleaseInfo) : UpdateCheckResult()
    data class UpToDate(val currentVersion: String) : UpdateCheckResult()
    data class Error(val message: String) : UpdateCheckResult()
}

class UpdateManager(private val apiClient: KamaApiClient) {

    suspend fun checkForUpdate(
        currentVersion: String = BuildConfig.VERSION_NAME.substringBefore("-")
    ): UpdateCheckResult {
        val result = apiClient.fetchLatestRelease()
        return result.fold(
            onSuccess = { release ->
                if (release.versionName.isBlank()) {
                    UpdateCheckResult.Error("Invalid release version metadata.")
                } else if (isNewerVersion(currentVersion, release.versionName)) {
                    UpdateCheckResult.UpdateAvailable(release)
                } else {
                    UpdateCheckResult.UpToDate(currentVersion)
                }
            },
            onFailure = { err ->
                UpdateCheckResult.Error(err.message ?: "Unable to check for updates.")
            }
        )
    }

    suspend fun downloadApk(
        context: Context,
        downloadUrl: String,
        fileName: String,
        sha256AssetUrl: String? = null,
        onProgress: (Float?) -> Unit = {}
    ): Result<File> = withContext(Dispatchers.IO) {
        runCatching {
            require(isTrustedDownloadUrl(downloadUrl)) {
                "Untrusted APK download host. Only official GitHub release URLs are permitted."
            }
            if (sha256AssetUrl.isNullOrBlank()) {
                throw SecurityException("Release SHA-256 checksum asset is missing; cannot verify APK integrity.")
            }
            require(isTrustedDownloadUrl(sha256AssetUrl)) {
                "Untrusted checksum download host."
            }

            val expectedSha256 = fetchExpectedSha256(sha256AssetUrl)
                ?: throw SecurityException("Invalid or empty SHA-256 checksum in release asset.")

            val safeName = sanitizeFileName(fileName)
            val updatesDir = File(context.cacheDir, "updates").apply { mkdirs() }
            val targetFile = File(updatesDir, safeName)
            val partialFile = File(updatesDir, "$safeName.part")
            if (partialFile.exists()) partialFile.delete()

            try {
                val conn = openTrustedConnection(downloadUrl, readTimeoutMs = 60_000)
                try {
                    if (conn.responseCode !in 200..299) {
                        throw IOException("Download failed with HTTP ${conn.responseCode}")
                    }
                    val contentLength = conn.contentLengthLong
                    if (contentLength > MAX_APK_BYTES) {
                        throw IOException("APK exceeds maximum allowed size (${MAX_APK_BYTES / (1024 * 1024)} MB).")
                    }

                    var totalRead = 0L
                    val buffer = ByteArray(16 * 1024)
                    conn.inputStream.use { input ->
                        partialFile.outputStream().use { output ->
                            while (true) {
                                val read = input.read(buffer)
                                if (read == -1) break
                                totalRead += read
                                if (totalRead > MAX_APK_BYTES) {
                                    throw IOException("APK download exceeded maximum allowed size.")
                                }
                                output.write(buffer, 0, read)
                                if (contentLength > 0) {
                                    onProgress((totalRead.toFloat() / contentLength.toFloat()).coerceIn(0f, 1f))
                                } else {
                                    onProgress(null)
                                }
                            }
                        }
                    }

                    if (totalRead < MIN_APK_BYTES) {
                        throw IOException("Downloaded file is too small to be a valid APK.")
                    }
                    if (!hasApkZipHeader(partialFile)) {
                        throw IOException("Downloaded file is not a valid APK archive.")
                    }

                    val actualSha256 = computeFileSha256(partialFile)
                    if (!actualSha256.equals(expectedSha256, ignoreCase = true)) {
                        throw SecurityException("APK SHA-256 checksum verification failed.")
                    }

                    if (targetFile.exists()) targetFile.delete()
                    if (!partialFile.renameTo(targetFile)) {
                        partialFile.copyTo(targetFile, overwrite = true)
                        partialFile.delete()
                    }
                    targetFile
                } finally {
                    conn.disconnect()
                }
            } catch (t: Throwable) {
                partialFile.delete()
                targetFile.delete()
                throw t
            }
        }
    }

    fun launchPackageInstaller(context: Context, apkFile: File): Result<Unit> = runCatching {
        val uri = FileProvider.getUriForFile(
            context,
            "${context.packageName}.fileprovider",
            apkFile
        )
        val intent = Intent(Intent.ACTION_VIEW).apply {
            setDataAndType(uri, "application/vnd.android.package-archive")
            addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        }
        try {
            context.startActivity(intent)
        } catch (e: ActivityNotFoundException) {
            throw IllegalStateException("No package installer available on this device.", e)
        }
    }

    private fun fetchExpectedSha256(checksumUrl: String): String? {
        val conn = openTrustedConnection(checksumUrl, readTimeoutMs = 15_000)
        return try {
            if (conn.responseCode !in 200..299) {
                throw IOException("Failed to fetch SHA-256 checksum (HTTP ${conn.responseCode}).")
            }
            val body = conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            parseSha256Text(body)
        } finally {
            conn.disconnect()
        }
    }

    private fun openTrustedConnection(urlString: String, readTimeoutMs: Int): HttpURLConnection {
        var currentUrl = urlString
        for (redirectCount in 0..5) {
            require(isTrustedDownloadUrl(currentUrl)) {
                "Redirected to untrusted host: $currentUrl"
            }
            val conn = (URL(currentUrl).openConnection() as HttpURLConnection).apply {
                connectTimeout = 20_000
                readTimeout = readTimeoutMs
                instanceFollowRedirects = false
                setRequestProperty("User-Agent", "kama-android/${BuildConfig.VERSION_NAME}")
            }
            val code = conn.responseCode
            if (code in 300..399) {
                val location = conn.getHeaderField("Location")
                conn.disconnect()
                if (location.isNullOrBlank()) {
                    throw IOException("HTTP $code redirect missing Location header")
                }
                currentUrl = URL(URL(currentUrl), location).toString()
                continue
            }
            return conn
        }
        throw IOException("Too many redirects while downloading update.")
    }

    companion object {
        const val MAX_APK_BYTES: Long = 50L * 1024L * 1024L
        const val MIN_APK_BYTES: Long = 1024L

        private val TRUSTED_HOSTS = setOf(
            "github.com",
            "objects.githubusercontent.com",
            "release-assets.githubusercontent.com",
            "github-releases.githubusercontent.com"
        )

        private val SHA256_REGEX = Regex("\\b([a-fA-F0-9]{64})\\b")

        fun isTrustedDownloadUrl(rawUrl: String): Boolean {
            return runCatching {
                val url = URL(rawUrl)
                url.protocol.equals("https", ignoreCase = true) &&
                    url.host.lowercase() in TRUSTED_HOSTS
            }.getOrDefault(false)
        }

        fun sanitizeFileName(rawName: String): String {
            val base = rawName.substringAfterLast('/').substringAfterLast('\\')
            val cleaned = base.replace(Regex("[^A-Za-z0-9._-]"), "_")
            val withExt = if (cleaned.endsWith(".apk", ignoreCase = true)) cleaned else "$cleaned.apk"
            return withExt.takeIf { it.length > 4 } ?: "kama-update.apk"
        }

        fun parseSha256Text(raw: String): String? =
            SHA256_REGEX.find(raw)?.groupValues?.getOrNull(1)?.lowercase()

        fun computeFileSha256(file: File): String {
            val digest = MessageDigest.getInstance("SHA-256")
            val buffer = ByteArray(16 * 1024)
            file.inputStream().use { input ->
                while (true) {
                    val read = input.read(buffer)
                    if (read == -1) break
                    digest.update(buffer, 0, read)
                }
            }
            return digest.digest().joinToString("") { "%02x".format(it) }
        }

        fun hasApkZipHeader(file: File): Boolean {
            if (!file.exists() || file.length() < 4) return false
            val header = ByteArray(4)
            file.inputStream().use { it.read(header) }
            return header[0] == 0x50.toByte() &&
                header[1] == 0x4B.toByte() &&
                header[2] == 0x03.toByte() &&
                header[3] == 0x04.toByte()
        }

        fun isNewerVersion(currentVersion: String, candidateVersion: String): Boolean {
            val currentParts = parseSemVer(currentVersion) ?: return false
            val candidateParts = parseSemVer(candidateVersion) ?: return false
            for (i in 0 until 3) {
                if (candidateParts[i] > currentParts[i]) return true
                if (candidateParts[i] < currentParts[i]) return false
            }
            return false
        }

        private fun parseSemVer(raw: String): List<Int>? {
            val clean = raw.trim().removePrefix("v").substringBefore("-")
            val parts = clean.split(".")
            if (parts.isEmpty() || parts.size > 3) return null
            val nums = parts.map { it.toIntOrNull() ?: return null }
            return listOf(
                nums.getOrElse(0) { 0 },
                nums.getOrElse(1) { 0 },
                nums.getOrElse(2) { 0 }
            )
        }
    }
}
