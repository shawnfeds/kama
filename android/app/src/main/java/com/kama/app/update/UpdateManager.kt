package com.kama.app.update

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

    suspend fun downloadApk(context: Context, downloadUrl: String, fileName: String): Result<File> =
        withContext(Dispatchers.IO) {
            runCatching {
                val url = URL(downloadUrl)
                require(url.protocol == "https") { "Only HTTPS APK downloads are permitted" }
                val updatesDir = File(context.cacheDir, "updates").apply { mkdirs() }
                val targetFile = File(updatesDir, fileName.ifBlank { "kama-update.apk" })
                val conn = (url.openConnection() as HttpURLConnection).apply {
                    connectTimeout = 20_000
                    readTimeout = 60_000
                    instanceFollowRedirects = true
                }
                try {
                    if (conn.responseCode !in 200..299) {
                        throw IOException("Download failed with HTTP ${conn.responseCode}")
                    }
                    conn.inputStream.use { input ->
                        targetFile.outputStream().use { output ->
                            input.copyTo(output)
                        }
                    }
                } finally {
                    conn.disconnect()
                }
                targetFile
            }
        }

    fun launchPackageInstaller(context: Context, apkFile: File) {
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
        context.startActivity(intent)
    }

    companion object {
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
