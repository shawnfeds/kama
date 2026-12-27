package com.kama.app.ui.screens

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.kama.app.data.model.JobVacancy
import com.kama.app.ui.components.KamaBrandHeader
import com.kama.app.ui.components.KamaJobCard

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun BookmarksScreen(
    bookmarks: List<JobVacancy>,
    onJobClick: (JobVacancy) -> Unit,
    onRemoveBookmark: (String) -> Unit
) {
    Column(modifier = Modifier.fillMaxSize()) {
        TopAppBar(
            colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.background),
            title = { KamaBrandHeader(subtitle = "Your bookmarked opportunities") }
        )
        if (bookmarks.isEmpty()) {
            Box(Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
                Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("No saved jobs yet", style = MaterialTheme.typography.titleMedium)
                    Text(
                        "Tap the bookmark icon on any listing to save it offline.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        } else {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                items(bookmarks, key = { it.id }) { job ->
                    KamaJobCard(
                        job = job,
                        isBookmarked = true,
                        onClick = { onJobClick(job) },
                        onToggleBookmark = { onRemoveBookmark(job.id) }
                    )
                }
            }
        }
    }
}
