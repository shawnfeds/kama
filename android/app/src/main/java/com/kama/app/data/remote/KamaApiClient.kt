package com.kama.app.data.remote

import com.kama.app.BuildConfig
import com.kama.app.data.model.EditionFeed
import com.kama.app.data.model.EditionIndex
import com.kama.app.data.model.GitHubReleaseInfo
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import org.json.JSONObject
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL

class KamaApiClient(
    private val dataBaseUrl: String = BuildConfig.DATA_BASE_URL,
    private val releasesApiUrl: String = BuildConfig.GITHUB_RELEASES_API
) {
    private val json = Json { ignoreUnknownKeys = true }

    suspend fun fetchLatestFeed(): Result<EditionFeed> = fetchFeed("$dataBaseUrl/latest.json")

    suspend fun fetchEditionFeed(date: String): Result<EditionFeed> =
        fetchFeed("$dataBaseUrl/editions/$date.json")

    suspend fun fetchEditionIndex(): Result<EditionIndex> = withContext(Dispatchers.IO) {
        runCatching {
            val raw = httpGet("$dataBaseUrl/index.json")
            json.decodeFromString<EditionIndex>(raw)
        }
    }

    suspend fun fetchLatestRelease(): Result<GitHubReleaseInfo> = withContext(Dispatchers.IO) {
        runCatching {
            val raw = httpGet(releasesApiUrl)
            parseGitHubReleaseJson(raw)
        }
    }

    private suspend fun fetchFeed(url: String): Result<EditionFeed> = withContext(Dispatchers.IO) {
        runCatching {
            val raw = httpGet(url)
            val feed = json.decodeFromString<EditionFeed>(raw)
            require(feed.schemaVersion == "1.0.0") {
                "Unsupported schemaVersion: ${feed.schemaVersion}"
            }
            require(feed.edition.publicationDate.matches(Regex("^\\d{4}-\\d{2}-\\d{2}$"))) {
                "Invalid publicationDate: ${feed.edition.publicationDate}"
            }
            feed
        }
    }

    private fun httpGet(urlString: String): String {
        val url = URL(urlString)
        require(url.protocol == "https") { "Only HTTPS URLs are permitted" }
        val conn = (url.openConnection() as HttpURLConnection).apply {
            connectTimeout = 15_000
            readTimeout = 20_000
            requestMethod = "GET"
            setRequestProperty("Accept", "application/json")
            setRequestProperty("User-Agent", "kama-android/${BuildConfig.VERSION_NAME}")
        }
        try {
            val code = conn.responseCode
            if (code !in 200..299) {
                throw IOException("HTTP $code for $urlString")
            }
            return conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
        } finally {
            conn.disconnect()
        }
    }

    companion object {
        fun parseGitHubReleaseJson(raw: String): GitHubReleaseInfo {
            val obj = JSONObject(raw)
            val tagName = obj.optString("tag_name", "")
            val versionName = tagName.removePrefix("v").trim()
            val body = obj.optString("body", "")
            val publishedAt = obj.optString("published_at", "")
            val assets = obj.optJSONArray("assets")
            var apkUrl: String? = null
            var apkName: String? = null
            if (assets != null) {
                for (i in 0 until assets.length()) {
                    val asset = assets.getJSONObject(i)
                    val name = asset.optString("name", "")
                    if (name.endsWith(".apk", ignoreCase = true)) {
                        apkUrl = asset.optString("browser_download_url", "").takeIf { it.startsWith("https://") }
                        apkName = name
                        break
                    }
                }
            }
            return GitHubReleaseInfo(
                tagName = tagName,
                versionName = versionName,
                releaseNotes = body,
                publishedAt = publishedAt,
                apkDownloadUrl = apkUrl,
                apkFileName = apkName
            )
        }
    }
}
