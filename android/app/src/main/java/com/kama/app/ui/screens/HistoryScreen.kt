package com.kama.app.ui.screens

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.kama.app.ui.viewmodel.DatePreset
import com.kama.app.ui.viewmodel.KamaUiState

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HistoryScreen(
    state: KamaUiState,
    onSelectPreset: (DatePreset) -> Unit,
    onSelectEditionDate: (String) -> Unit
) {
    var customDateInput by remember { mutableStateOf(state.filters.customDate ?: "") }

    Column(modifier = Modifier.fillMaxSize()) {
        TopAppBar(title = { Text("Newspaper History") })
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text("Quick Date Ranges", style = MaterialTheme.typography.titleMedium)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf(DatePreset.TODAY, DatePreset.YESTERDAY, DatePreset.LAST_7_DAYS).forEach { preset ->
                    FilterChip(
                        selected = state.filters.datePreset == preset,
                        onClick = { onSelectPreset(preset) },
                        label = { Text(preset.label) }
                    )
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                OutlinedTextField(
                    value = customDateInput,
                    onValueChange = { customDateInput = it },
                    label = { Text("Custom date (YYYY-MM-DD)") },
                    modifier = Modifier.weight(1f),
                    singleLine = true
                )
                Button(
                    onClick = {
                        val trimmed = customDateInput.trim()
                        if (trimmed.matches(Regex("^\\d{4}-\\d{2}-\\d{2}$"))) {
                            onSelectEditionDate(trimmed)
                        }
                    },
                    modifier = Modifier.padding(top = 8.dp)
                ) {
                    Text("Load")
                }
            }

            HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))
            Text("Available Editions", style = MaterialTheme.typography.titleMedium)
        }

        if (state.editionIndex.isEmpty()) {
            Text(
                "No historical edition index loaded yet.",
                modifier = Modifier.padding(horizontal = 16.dp),
                style = MaterialTheme.typography.bodyMedium
            )
        } else {
            LazyColumn(
                contentPadding = PaddingValues(horizontal = 16.dp, vertical = 4.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                items(state.editionIndex, key = { it.publicationDate }) { item ->
                    ElevatedCard(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable { onSelectEditionDate(item.publicationDate) }
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth().padding(16.dp),
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Column {
                                Text(item.publicationDate, style = MaterialTheme.typography.titleMedium)
                                Text(
                                    "${item.jobCount} vacancies • ${item.adCount} ads",
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                            Text(item.status, style = MaterialTheme.typography.labelMedium)
                        }
                    }
                }
            }
        }
    }
}
