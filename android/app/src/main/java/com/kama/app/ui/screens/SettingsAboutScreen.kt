package com.kama.app.ui.screens

import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.kama.app.BuildConfig
import com.kama.app.ui.viewmodel.KamaUiState
import com.kama.app.update.UpdateCheckResult

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SettingsAboutScreen(
    state: KamaUiState,
    onCheckUpdates: () -> Unit,
    onDownloadUpdate: (url: String, fileName: String) -> Unit,
    onDismissUpdate: () -> Unit
) {
    val context = LocalContext.current

    Column(modifier = Modifier.fillMaxSize()) {
        TopAppBar(title = { Text("About kāma") })
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            ElevatedCard(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("kāma", style = MaterialTheme.typography.headlineSmall)
                    Text("Goa's daily job listings", style = MaterialTheme.typography.bodyMedium)
                    Text(
                        "Version ${BuildConfig.VERSION_NAME} • Application ID: ${BuildConfig.APPLICATION_ID}",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            ElevatedCard(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("App Updates", style = MaterialTheme.typography.titleMedium)
                    Text(
                        "Updates are distributed through official GitHub Releases. Installation requires your confirmation.",
                        style = MaterialTheme.typography.bodyMedium
                    )
                    Button(
                        onClick = onCheckUpdates,
                        enabled = !state.isCheckingUpdate
                    ) {
                        Text(if (state.isCheckingUpdate) "Checking..." else "Check for Updates")
                    }
                }
            }

            ElevatedCard(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("Privacy & Source", style = MaterialTheme.typography.titleMedium)
                    Text(
                        "kāma requires no account, contains no ads or analytics, and indexes daily job advertisements from O Heraldo ePaper (Goa) with direct links to the original newspaper pages.",
                        style = MaterialTheme.typography.bodyMedium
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
                                onDownloadUpdate(apkUrl, fileName)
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
