package com.kama.app.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.unit.dp
import com.kama.app.BuildConfig
import com.kama.app.R
import com.kama.app.data.local.ThemeMode
import com.kama.app.ui.components.KamaBrandHeader
import com.kama.app.ui.viewmodel.KamaUiState
import com.kama.app.update.UpdateCheckResult

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun SettingsAboutScreen(
    state: KamaUiState,
    onThemeChange: (ThemeMode) -> Unit,
    onCheckUpdates: () -> Unit,
    onDownloadUpdate: (url: String, fileName: String, sha256Url: String?) -> Unit,
    onDismissUpdate: () -> Unit
) {
    Column(modifier = Modifier.fillMaxSize()) {
        TopAppBar(
            colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.background),
            title = { KamaBrandHeader(subtitle = "Settings & app updates") }
        )
        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(18.dp),
                color = MaterialTheme.colorScheme.surface,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
            ) {
                Row(
                    modifier = Modifier.padding(16.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(14.dp)
                ) {
                    Image(
                        painter = painterResource(id = R.drawable.ic_kama_mark),
                        contentDescription = "kāma logo",
                        modifier = Modifier.size(44.dp)
                    )
                    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text("kāma", style = MaterialTheme.typography.headlineSmall)
                        Text("Goa's daily job listings", style = MaterialTheme.typography.bodyMedium)
                        Text(
                            "Version ${BuildConfig.VERSION_NAME} • ${BuildConfig.APPLICATION_ID}",
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }

            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(18.dp),
                color = MaterialTheme.colorScheme.surface,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
            ) {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("Appearance", style = MaterialTheme.typography.titleMedium)
                    Text(
                        "Choose how kāma looks across all screens.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        ThemeMode.entries.forEach { mode ->
                            FilterChip(
                                selected = state.themeMode == mode,
                                onClick = { onThemeChange(mode) },
                                label = { Text(mode.label) }
                            )
                        }
                    }
                }
            }

            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(18.dp),
                color = MaterialTheme.colorScheme.surface,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
            ) {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("App Updates", style = MaterialTheme.typography.titleMedium)
                    Text(
                        "Updates are distributed through official GitHub Releases. Installation requires your confirmation.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Button(
                        onClick = onCheckUpdates,
                        enabled = !state.isCheckingUpdate,
                        shape = RoundedCornerShape(12.dp)
                    ) {
                        Text(if (state.isCheckingUpdate) "Checking..." else "Check for Updates")
                    }
                }
            }

            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(18.dp),
                color = MaterialTheme.colorScheme.surface,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
            ) {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("Privacy & Source", style = MaterialTheme.typography.titleMedium)
                    Text(
                        "kāma requires no account, contains no ads or analytics, and indexes daily job advertisements from O Heraldo ePaper (Goa) with direct links to the original newspaper pages.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }
    }

    when (val update = state.updateState) {
        is UpdateCheckResult.UpdateAvailable -> {
            AlertDialog(
                onDismissRequest = onDismissUpdate,
                title = { Text("Update Available (${update.release.tagName})") },
                text = {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(update.release.releaseNotes.ifBlank { "A newer version of kāma is available." })
                        if (state.isDownloadingUpdate) {
                            val progress = state.downloadProgress
                            if (progress != null) {
                                LinearProgressIndicator(
                                    progress = { progress },
                                    modifier = Modifier.fillMaxWidth()
                                )
                                Text("Downloading & verifying SHA-256... ${(progress * 100).toInt()}%", style = MaterialTheme.typography.labelMedium)
                            } else {
                                LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                                Text("Downloading & verifying SHA-256...", style = MaterialTheme.typography.labelMedium)
                            }
                        }
                        if (state.updateMessage != null) {
                            Text(state.updateMessage, color = MaterialTheme.colorScheme.error)
                        }
                    }
                },
                confirmButton = {
                    val apkUrl = update.release.apkDownloadUrl
                    val fileName = update.release.apkFileName ?: "kama-${update.release.tagName}.apk"
                    Button(
                        enabled = apkUrl != null && !state.isDownloadingUpdate,
                        onClick = {
                            if (apkUrl != null) {
                                onDownloadUpdate(apkUrl, fileName, update.release.sha256AssetUrl)
                            }
                        }
                    ) {
                        Text(if (state.isDownloadingUpdate) "Downloading..." else "Download & Install")
                    }
                },
                dismissButton = {
                    TextButton(onClick = onDismissUpdate) { Text("Later") }
                }
            )
        }
        is UpdateCheckResult.UpToDate -> {
            AlertDialog(
                onDismissRequest = onDismissUpdate,
                title = { Text("Up to date") },
                text = { Text("You are running the latest version (${update.currentVersion}).") },
                confirmButton = { TextButton(onClick = onDismissUpdate) { Text("OK") } }
            )
        }
        is UpdateCheckResult.Error -> {
            AlertDialog(
                onDismissRequest = onDismissUpdate,
                title = { Text("Update check failed") },
                text = { Text(update.message) },
                confirmButton = { TextButton(onClick = onDismissUpdate) { Text("OK") } }
            )
        }
        null -> Unit
    }
}
