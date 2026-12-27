package com.kama.app

import com.kama.app.data.remote.KamaApiClient
import com.kama.app.update.UpdateManager
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SemVerUpdateTest {

    @Test
    fun versionComparisonHandlesMajorMinorPatch() {
        assertTrue(UpdateManager.isNewerVersion("1.0.0", "1.0.1"))
        assertTrue(UpdateManager.isNewerVersion("1.0.0", "1.1.0"))
        assertTrue(UpdateManager.isNewerVersion("1.2.3", "2.0.0"))
        assertFalse(UpdateManager.isNewerVersion("1.0.0", "1.0.0"))
        assertFalse(UpdateManager.isNewerVersion("1.1.0", "1.0.9"))
        assertFalse(UpdateManager.isNewerVersion("1.0.0", "invalid"))
    }

    @Test
    fun parseGitHubReleaseJsonExtractsApkAndSha256Asset() {
        val raw = """
            {
              "tag_name": "v1.0.1",
              "body": "Bug fixes and improved OCR",
              "published_at": "2026-12-27T08:00:00Z",
              "assets": [
                {
                  "name": "kama-v1.0.1.apk",
                  "browser_download_url": "https://github.com/shawnfeds/kama/releases/download/v1.0.1/kama-v1.0.1.apk"
                },
                {
                  "name": "kama-v1.0.1.apk.sha256",
                  "browser_download_url": "https://github.com/shawnfeds/kama/releases/download/v1.0.1/kama-v1.0.1.apk.sha256"
                }
              ]
            }
        """.trimIndent()
        val info = KamaApiClient.parseGitHubReleaseJson(raw)
        assertEquals("v1.0.1", info.tagName)
        assertEquals("1.0.1", info.versionName)
        assertEquals("kama-v1.0.1.apk", info.apkFileName)
        assertTrue(info.apkDownloadUrl!!.startsWith("https://"))
        assertTrue(info.sha256AssetUrl!!.endsWith(".sha256"))
    }

    @Test
    fun trustedHostAndFilenameSanitizationAndSha256Parsing() {
        assertTrue(UpdateManager.isTrustedDownloadUrl("https://github.com/shawnfeds/kama/releases/download/v1.0.0/kama-v1.0.0.apk"))
        assertTrue(UpdateManager.isTrustedDownloadUrl("https://objects.githubusercontent.com/some/path.apk"))
        assertFalse(UpdateManager.isTrustedDownloadUrl("http://github.com/shawnfeds/kama/file.apk"))
        assertFalse(UpdateManager.isTrustedDownloadUrl("https://evil.example.com/kama.apk"))

        assertEquals("kama-v1.0.0.apk", UpdateManager.sanitizeFileName("../../kama-v1.0.0.apk"))
        val digest = "a".repeat(64)
        assertEquals(digest, UpdateManager.parseSha256Text("$digest  kama-v1.0.0.apk\n"))
        assertEquals(null, UpdateManager.parseSha256Text("invalid"))
    }
}
