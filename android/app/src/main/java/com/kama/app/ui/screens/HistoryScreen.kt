package com.kama.app.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.unit.dp
import com.kama.app.ui.components.KamaBrandHeader
import com.kama.app.ui.components.kamaInputColors
import com.kama.app.ui.viewmodel.DatePreset
import com.kama.app.ui.viewmodel.KamaUiState
import com.kama.app.ui.viewmodel.KamaViewModel

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HistoryScreen(
    state: KamaUiState,
    onSelectPreset: (DatePreset) -> Unit,
    onSelectEditionDate: (String) -> Unit
) {
    var customDateInput by remember { mutableStateOf(state.filters.customDate ?: "") }
    var dateValidationError by remember { mutableStateOf<String?>(null) }

    Column(modifier = Modifier.fillMaxSize()) {
        TopAppBar(
            colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.background),
            title = { KamaBrandHeader(subtitle = "Browse past O Heraldo editions") }
        )
        Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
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

            Text("Custom Edition Date", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                OutlinedTextField(
                    value = customDateInput,
                    onValueChange = {
                        customDateInput = it
                        dateValidationError = null
                    },
                    placeholder = { Text("YYYY-MM-DD (e.g. 2026-12-27)", style = MaterialTheme.typography.bodyMedium) },
                    textStyle = MaterialTheme.typography.bodyMedium,
                    colors = kamaInputColors(),
                    isError = dateValidationError != null,
                    modifier = Modifier.weight(1f).defaultMinSize(minHeight = 52.dp),
                    shape = RoundedCornerShape(12.dp),
                    singleLine = true
                )
                Button(
                    onClick = {
                        val trimmed = customDateInput.trim()
                        if (KamaViewModel.isValidCalendarDate(trimmed)) {
                            dateValidationError = null
                            onSelectEditionDate(trimmed)
                        } else {
                            dateValidationError = "Enter a valid calendar date in YYYY-MM-DD format."
                        }
                    },
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Text("Load")
                }
            }
            if (dateValidationError != null) {
                Text(
                    text = dateValidationError!!,
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.error
                )
            }

            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            Text("Available Editions", style = MaterialTheme.typography.titleMedium)
        }

        if (state.editionIndex.isEmpty()) {
            Text(
                "No historical edition index loaded yet.",
                modifier = Modifier.padding(horizontal = 16.dp),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        } else {
            LazyColumn(
                contentPadding = PaddingValues(horizontal = 16.dp, vertical = 4.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp)
            ) {
                items(state.editionIndex, key = { it.publicationDate }) { item ->
                    Surface(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(16.dp))
                            .clickable { onSelectEditionDate(item.publicationDate) },
                        shape = RoundedCornerShape(16.dp),
                        color = MaterialTheme.colorScheme.surface,
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth().padding(16.dp),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Column {
                                Text(item.publicationDate, style = MaterialTheme.typography.titleMedium)
                                Text(
                                    "${item.jobCount} vacancies • ${item.adCount} ads",
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                            Surface(
                                shape = RoundedCornerShape(8.dp),
                                color = MaterialTheme.colorScheme.secondaryContainer
                            ) {
                                Text(
                                    item.status,
                                    modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                                    style = MaterialTheme.typography.labelMedium,
                                    color = MaterialTheme.colorScheme.onSecondaryContainer
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}
