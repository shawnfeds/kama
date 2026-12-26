package com.kama.app.ui.screens

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.widget.Toast
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.BookmarkBorder
import androidx.compose.material.icons.filled.Call
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.Email
import androidx.compose.material.icons.filled.OpenInBrowser
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.kama.app.data.model.JobVacancy

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun JobDetailScreen(
    job: JobVacancy,
    isBookmarked: Boolean,
    onBack: () -> Unit,
    onToggleBookmark: () -> Unit
) {
    val context = LocalContext.current

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Job Details") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                }
            )
        }
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(job.title, style = MaterialTheme.typography.headlineSmall)
            if (!job.company.isNullOrBlank()) {
                Text(
                    job.company,
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.primary
                )
            }

            DetailRow("Location", job.location ?: "Goa")
            DetailRow("Category", job.category)
            DetailRow("Published", "${job.publicationDate} (${job.newspaperSource}, Page ${job.pageNumber})")
            job.salary?.let { DetailRow("Salary", it) }
            job.experience?.let { DetailRow("Experience", it) }
            job.qualification?.let { DetailRow("Qualification", it) }
            job.employmentType?.let { DetailRow("Type", it) }
            job.walkInDetails?.let { DetailRow("Walk-in Interview", it) }
            job.applicationDeadline?.let { DetailRow("Deadline", it) }

            if (job.occurrenceCount > 1) {
                DetailRow(
                    "Advertisement History",
                    "Seen ${job.occurrenceCount} times (${job.firstSeenDate} to ${job.lastSeenDate})"
                )
            }

            HorizontalDivider()
            Text("Description", style = MaterialTheme.typography.titleMedium)
            Text(job.description, style = MaterialTheme.typography.bodyMedium)

            if (job.isLowConfidence) {
                Surface(
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    shape = MaterialTheme.shapes.small
                ) {
                    Text(
                        "Note: Extracted with lower OCR confidence (${(job.ocrConfidence * 100).toInt()}%). Verify details against the original newspaper page.",
                        modifier = Modifier.padding(10.dp),
                        style = MaterialTheme.typography.labelMedium
                    )
                }
            }

            HorizontalDivider()
            // Action buttons (strictly conditional on available data, no Apply button)
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                if (job.contactPhone.isNotEmpty()) {
                    FilledTonalButton(onClick = {
                        val intent = Intent(Intent.ACTION_DIAL, Uri.parse("tel:${job.contactPhone.first()}"))
                        context.startActivity(intent)
                    }) {
                        Icon(Icons.Default.Call, contentDescription = null)
                        Spacer(Modifier.width(6.dp))
                        Text("CALL")
                    }
                }

                if (job.contactEmail.isNotEmpty()) {
                    FilledTonalButton(onClick = {
                        val intent = Intent(Intent.ACTION_SENDTO, Uri.parse("mailto:${job.contactEmail.first()}"))
                        context.startActivity(intent)
                    }) {
                        Icon(Icons.Default.Email, contentDescription = null)
                        Spacer(Modifier.width(6.dp))
                        Text("EMAIL")
                    }
                }

                FilledTonalButton(onClick = onToggleBookmark) {
                    Icon(
                        if (isBookmarked) Icons.Default.Bookmark else Icons.Default.BookmarkBorder,
                        contentDescription = null
                    )
                    Spacer(Modifier.width(6.dp))
                    Text(if (isBookmarked) "SAVED" else "SAVE")
                }

                FilledTonalButton(onClick = {
                    val shareText = buildString {
                        append("${job.title}")
                        job.company?.let { append(" at $it") }
                        job.location?.let { append(" ($it)") }
                        append("\nPublished in O Heraldo (${job.publicationDate})\n${job.sourceUrl}")
                    }
                    val intent = Intent(Intent.ACTION_SEND).apply {
                        type = "text/plain"
                        putExtra(Intent.EXTRA_TEXT, shareText)
                    }
                    context.startActivity(Intent.createChooser(intent, "Share job"))
                }) {
                    Icon(Icons.Default.Share, contentDescription = null)
                    Spacer(Modifier.width(6.dp))
                    Text("SHARE")
                }

                if (job.sourceUrl.startsWith("https://")) {
                    FilledTonalButton(onClick = {
                        val intent = Intent(Intent.ACTION_VIEW, Uri.parse(job.sourceUrl))
                        context.startActivity(intent)
                    }) {
                        Icon(Icons.Default.OpenInBrowser, contentDescription = null)
                        Spacer(Modifier.width(6.dp))
                        Text("VIEW AD")
                    }
                }

                FilledTonalButton(onClick = {
                    val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                    val summary = "${job.title} - ${job.company ?: "Goa"} | ${job.contactPhone.firstOrNull() ?: job.contactEmail.firstOrNull() ?: job.sourceUrl}"
                    clipboard.setPrimaryClip(ClipData.newPlainText("kāma job", summary))
                    Toast.makeText(context, "Copied to clipboard", Toast.LENGTH_SHORT).show()
                }) {
                    Icon(Icons.Default.ContentCopy, contentDescription = null)
                    Spacer(Modifier.width(6.dp))
                    Text("COPY")
                }
            }
        }
    }
}

@Composable
private fun DetailRow(label: String, value: String) {
    Column {
        Text(label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(value, style = MaterialTheme.typography.bodyMedium)
    }
}
