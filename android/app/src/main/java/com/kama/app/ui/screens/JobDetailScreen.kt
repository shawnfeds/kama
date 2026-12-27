package com.kama.app.ui.screens

import android.content.ActivityNotFoundException
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.widget.Toast
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.BookmarkBorder
import androidx.compose.material.icons.filled.Call
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.Email
import androidx.compose.material.icons.filled.Image
import androidx.compose.material.icons.filled.LocationOn
import androidx.compose.material.icons.filled.Newspaper
import androidx.compose.material.icons.filled.OpenInBrowser
import androidx.compose.material.icons.filled.Share
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.kama.app.BuildConfig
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
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.background),
                title = { Text("Job Details") },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = "Back")
                    }
                },
                actions = {
                    IconButton(onClick = onToggleBookmark) {
                        Icon(
                            if (isBookmarked) Icons.Default.Bookmark else Icons.Default.BookmarkBorder,
                            contentDescription = if (isBookmarked) "Remove bookmark" else "Save job",
                            tint = if (isBookmarked) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
                        )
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
            verticalArrangement = Arrangement.spacedBy(14.dp)
        ) {
            // Header Card
            Surface(
                shape = RoundedCornerShape(20.dp),
                color = MaterialTheme.colorScheme.surface,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
            ) {
                Column(modifier = Modifier.fillMaxWidth().padding(18.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(job.title, style = MaterialTheme.typography.headlineSmall)
                    if (!job.company.isNullOrBlank()) {
                        Text(
                            job.company,
                            style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.primary
                        )
                    }
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        Icon(Icons.Default.LocationOn, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(16.dp))
                        Text(job.location ?: "Goa", style = MaterialTheme.typography.bodyMedium)
                        Text("•", color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text(job.category, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    if (!job.salary.isNullOrBlank()) {
                        Surface(
                            shape = RoundedCornerShape(10.dp),
                            color = MaterialTheme.colorScheme.secondaryContainer
                        ) {
                            Text(
                                text = "Salary: ${job.salary}",
                                modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.onSecondaryContainer,
                                fontWeight = FontWeight.SemiBold
                            )
                        }
                    }
                }
            }

            // Structured Details Card
            val details = listOfNotNull(
                job.experience?.let { "Experience" to it },
                job.qualification?.let { "Qualification" to it },
                job.employmentType?.let { "Employment Type" to it },
                job.walkInDetails?.let { "Walk-in Interview" to it },
                job.applicationDeadline?.let { "Application Deadline" to it },
                if (job.occurrenceCount > 1) {
                    "Advertisement History" to "Seen ${job.occurrenceCount} times (${job.firstSeenDate} to ${job.lastSeenDate})"
                } else null
            )
            if (details.isNotEmpty()) {
                SectionCard(title = "Requirements & Details") {
                    details.forEach { (label, value) ->
                        DetailRow(label, value)
                    }
                }
            }

            // About / Description Card
            SectionCard(title = "About the Job") {
                Text(job.description, style = MaterialTheme.typography.bodyMedium)
                if (job.isLowConfidence) {
                    Spacer(Modifier.height(8.dp))
                    Surface(
                        color = MaterialTheme.colorScheme.surfaceVariant,
                        shape = RoundedCornerShape(10.dp)
                    ) {
                        Text(
                            "Extracted with lower OCR confidence (${(job.ocrConfidence * 100).toInt()}%). Verify details against the original newspaper ad.",
                            modifier = Modifier.padding(10.dp),
                            style = MaterialTheme.typography.labelMedium
                        )
                    }
                }
            }

            // Source Reference Card
            SectionCard(title = "Newspaper Source") {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Icon(Icons.Default.Newspaper, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                    Column {
                        Text(job.newspaperSource, style = MaterialTheme.typography.titleMedium)
                        Text(
                            "${job.publicationDate} • Page ${job.pageNumber}",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
            }

            // Actions (strictly conditional on available data; no Apply button)
            SectionCard(title = "Actions") {
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    if (job.contactPhone.isNotEmpty()) {
                        Button(onClick = {
                            safeStartActivity(
                                context,
                                Intent(Intent.ACTION_DIAL, Uri.parse("tel:${job.contactPhone.first()}")),
                                "No phone app available to place calls."
                            )
                        }, shape = RoundedCornerShape(12.dp)) {
                            Icon(Icons.Default.Call, contentDescription = null)
                            Spacer(Modifier.width(6.dp))
                            Text("CALL")
                        }
                    }

                    if (job.contactEmail.isNotEmpty()) {
                        Button(onClick = {
                            safeStartActivity(
                                context,
                                Intent(Intent.ACTION_SENDTO, Uri.parse("mailto:${job.contactEmail.first()}")),
                                "No email app available."
                            )
                        }, shape = RoundedCornerShape(12.dp)) {
                            Icon(Icons.Default.Email, contentDescription = null)
                            Spacer(Modifier.width(6.dp))
                            Text("EMAIL")
                        }
                    }

                    FilledTonalButton(onClick = onToggleBookmark, shape = RoundedCornerShape(12.dp)) {
                        Icon(if (isBookmarked) Icons.Default.Bookmark else Icons.Default.BookmarkBorder, contentDescription = null)
                        Spacer(Modifier.width(6.dp))
                        Text(if (isBookmarked) "SAVED" else "SAVE")
                    }

                    FilledTonalButton(onClick = {
                        val shareText = buildString {
                            append(job.title)
                            job.company?.let { append(" at $it") }
                            job.location?.let { append(" ($it)") }
                            append("\nPublished in ${job.newspaperSource} (${job.publicationDate})\n${job.sourceUrl}")
                        }
                        val intent = Intent(Intent.ACTION_SEND).apply {
                            type = "text/plain"
                            putExtra(Intent.EXTRA_TEXT, shareText)
                        }
                        safeStartActivity(
                            context,
                            Intent.createChooser(intent, "Share job"),
                            "Unable to open share menu."
                        )
                    }, shape = RoundedCornerShape(12.dp)) {
                        Icon(Icons.Default.Share, contentDescription = null)
                        Spacer(Modifier.width(6.dp))
                        Text("SHARE")
                    }

                    if (!job.adCropRef.isNullOrBlank()) {
                        FilledTonalButton(onClick = {
                            val cropUrl = "${BuildConfig.DATA_BASE_URL}/${job.adCropRef}"
                            safeStartActivity(
                                context,
                                Intent(Intent.ACTION_VIEW, Uri.parse(cropUrl)),
                                "No browser app available to view ad crop."
                            )
                        }, shape = RoundedCornerShape(12.dp)) {
                            Icon(Icons.Default.Image, contentDescription = null)
                            Spacer(Modifier.width(6.dp))
                            Text("VIEW AD CROP")
                        }
                    }

                    if (job.sourceUrl.startsWith("https://")) {
                        FilledTonalButton(onClick = {
                            safeStartActivity(
                                context,
                                Intent(Intent.ACTION_VIEW, Uri.parse(job.sourceUrl)),
                                "No browser app available to view source ad."
                            )
                        }, shape = RoundedCornerShape(12.dp)) {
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
                    }, shape = RoundedCornerShape(12.dp)) {
                        Icon(Icons.Default.ContentCopy, contentDescription = null)
                        Spacer(Modifier.width(6.dp))
                        Text("COPY")
                    }
                }
            }
        }
    }
}

@Composable
private fun SectionCard(title: String, content: @Composable ColumnScope.() -> Unit) {
    Surface(
        shape = RoundedCornerShape(18.dp),
        color = MaterialTheme.colorScheme.surface,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
    ) {
        Column(modifier = Modifier.fillMaxWidth().padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium)
            content()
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

private fun safeStartActivity(context: Context, intent: Intent, fallbackMessage: String) {
    try {
        context.startActivity(intent)
    } catch (_: ActivityNotFoundException) {
        Toast.makeText(context, fallbackMessage, Toast.LENGTH_SHORT).show()
    } catch (_: SecurityException) {
        Toast.makeText(context, fallbackMessage, Toast.LENGTH_SHORT).show()
    }
}
