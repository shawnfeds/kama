package com.kama.app.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Sort
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Tune
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.kama.app.data.model.JobVacancy
import com.kama.app.ui.components.DailyVacancySummaryCard
import com.kama.app.ui.components.KamaBrandHeader
import com.kama.app.ui.components.KamaJobCard
import com.kama.app.ui.components.KamaSplashLoading
import com.kama.app.ui.components.kamaInputColors
import com.kama.app.ui.viewmodel.FilterState
import com.kama.app.ui.viewmodel.KamaUiState
import com.kama.app.ui.viewmodel.SortOrder

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun HomeScreen(
    state: KamaUiState,
    onSearchChange: (String) -> Unit,
    onUpdateFilters: ((FilterState) -> FilterState) -> Unit,
    onResetFilters: () -> Unit,
    onSortChange: (SortOrder) -> Unit,
    onRefresh: () -> Unit,
    onLoadMore: () -> Unit,
    onJobClick: (JobVacancy) -> Unit,
    onToggleBookmark: (JobVacancy) -> Unit
) {
    var showFilterSheet by remember { mutableStateOf(false) }
    var showSortMenu by remember { mutableStateOf(false) }

    Column(modifier = Modifier.fillMaxSize()) {
        TopAppBar(
            colors = TopAppBarDefaults.topAppBarColors(
                containerColor = MaterialTheme.colorScheme.background
            ),
            title = { KamaBrandHeader() },
            actions = {
                Box {
                    IconButton(onClick = { showSortMenu = true }) {
                        Icon(Icons.AutoMirrored.Filled.Sort, contentDescription = "Sort jobs")
                    }
                    DropdownMenu(expanded = showSortMenu, onDismissRequest = { showSortMenu = false }) {
                        SortOrder.entries.forEach { order ->
                            DropdownMenuItem(
                                text = { Text(order.label) },
                                onClick = {
                                    onSortChange(order)
                                    showSortMenu = false
                                }
                            )
                        }
                    }
                }
                IconButton(onClick = { showFilterSheet = true }) {
                    BadgedBox(badge = {
                        if (state.filters.activeCount > 0) {
                            Badge { Text(state.filters.activeCount.toString()) }
                        }
                    }) {
                        Icon(Icons.Default.Tune, contentDescription = "Filter jobs")
                    }
                }
                IconButton(onClick = onRefresh) {
                    Icon(Icons.Default.Refresh, contentDescription = "Refresh")
                }
            }
        )

        if (state.isLoading && state.jobs.isEmpty()) {
            KamaSplashLoading()
            return@Column
        }

        // Modern rounded search bar + filter trigger
        OutlinedTextField(
            value = state.searchQuery,
            onValueChange = onSearchChange,
            modifier = Modifier
                .fillMaxWidth()
                .defaultMinSize(minHeight = 52.dp)
                .padding(horizontal = 16.dp, vertical = 6.dp),
            shape = RoundedCornerShape(14.dp),
            textStyle = MaterialTheme.typography.bodyMedium,
            placeholder = {
                Text(
                    "Search jobs, companies, locations...",
                    style = MaterialTheme.typography.bodyMedium,
                    maxLines = 1
                )
            },
            leadingIcon = {
                Icon(
                    Icons.Default.Search,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onSurfaceVariant
                )
            },
            trailingIcon = {
                if (state.searchQuery.isNotEmpty()) {
                    IconButton(onClick = { onSearchChange("") }) {
                        Icon(Icons.Default.Close, contentDescription = "Clear search")
                    }
                }
            },
            colors = kamaInputColors(),
            singleLine = true
        )

        // Interactive Quick Filter Chips
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .horizontalScroll(rememberScrollState())
                .padding(horizontal = 16.dp, vertical = 4.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            FilterChip(
                selected = state.filters.fresherOnly,
                onClick = { onUpdateFilters { it.copy(fresherOnly = !it.fresherOnly) } },
                label = { Text("Fresher") }
            )
            FilterChip(
                selected = state.filters.salaryOnly,
                onClick = { onUpdateFilters { it.copy(salaryOnly = !it.salaryOnly) } },
                label = { Text("Salary listed") }
            )
            FilterChip(
                selected = state.filters.walkInOnly,
                onClick = { onUpdateFilters { it.copy(walkInOnly = !it.walkInOnly) } },
                label = { Text("Walk-in") }
            )
            if (state.filters.activeCount > 0 || state.searchQuery.isNotEmpty()) {
                AssistChip(onClick = onResetFilters, label = { Text("Reset") })
            }
        }

        // Offline & Availability Banners
        if (state.isOffline) {
            Surface(
                color = MaterialTheme.colorScheme.surfaceVariant,
                modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
                shape = RoundedCornerShape(12.dp)
            ) {
                Text(
                    "Offline mode — showing locally cached listings.",
                    modifier = Modifier.padding(12.dp),
                    style = MaterialTheme.typography.labelMedium
                )
            }
        }

        if (!state.isTodayEditionAvailable && state.latestEditionDate != null) {
            Surface(
                color = MaterialTheme.colorScheme.secondaryContainer,
                modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
                shape = RoundedCornerShape(12.dp)
            ) {
                Text(
                    "Today's O Heraldo edition is not yet available. Showing latest edition: ${state.latestEditionDate}.",
                    modifier = Modifier.padding(12.dp),
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSecondaryContainer
                )
            }
        }

        when {
            state.errorMessage != null && state.jobs.isEmpty() -> {
                Box(Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
                    Surface(
                        shape = RoundedCornerShape(20.dp),
                        color = MaterialTheme.colorScheme.surface,
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
                    ) {
                        Column(
                            modifier = Modifier.padding(24.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                            verticalArrangement = Arrangement.spacedBy(12.dp)
                        ) {
                            Text("Unable to load listings", style = MaterialTheme.typography.titleMedium)
                            Text(state.errorMessage, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                            Button(onClick = onRefresh) { Text("Retry") }
                        }
                    }
                }
            }
            state.jobs.isEmpty() -> {
                Box(Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text("No matching job listings found.", style = MaterialTheme.typography.titleMedium)
                        Text(
                            "Try clearing your search or adjusting filters.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        if (state.filters.activeCount > 0 || state.searchQuery.isNotEmpty()) {
                            TextButton(onClick = onResetFilters) { Text("Reset filters") }
                        }
                    }
                }
            }
            else -> {
                LazyColumn(
                    modifier = Modifier.fillMaxSize(),
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    item(key = "summary") {
                        DailyVacancySummaryCard(
                            jobCount = state.totalMatchingJobs,
                            editionDate = state.latestEditionDate,
                            isTodayAvailable = state.isTodayEditionAvailable
                        )
                    }
                    items(state.jobs, key = { it.id }) { job ->
                        KamaJobCard(
                            job = job,
                            isBookmarked = job.id in state.bookmarkedIds,
                            onClick = { onJobClick(job) },
                            onToggleBookmark = { onToggleBookmark(job) }
                        )
                    }
                    if (state.hasMoreJobs) {
                        item(key = "load_more") {
                            OutlinedButton(
                                onClick = onLoadMore,
                                modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
                                shape = RoundedCornerShape(12.dp)
                            ) {
                                Text("Load More (${state.jobs.size} of ${state.totalMatchingJobs})")
                            }
                        }
                    }
                }
            }
        }
    }

    if (showFilterSheet) {
        FilterModalSheet(
            filters = state.filters,
            onDismiss = { showFilterSheet = false },
            onApply = { updated ->
                onUpdateFilters { updated }
                showFilterSheet = false
            },
            onReset = {
                onResetFilters()
                showFilterSheet = false
            }
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
private fun FilterModalSheet(
    filters: FilterState,
    onDismiss: () -> Unit,
    onApply: (FilterState) -> Unit,
    onReset: () -> Unit
) {
    var location by remember { mutableStateOf(filters.location ?: "") }
    var category by remember { mutableStateOf(filters.category ?: "") }
    var qualification by remember { mutableStateOf(filters.qualification ?: "") }
    var experience by remember { mutableStateOf(filters.experience ?: "") }
    var employmentType by remember { mutableStateOf(filters.employmentType) }
    val empOptions = listOf(null to "All", "Full-time" to "Full-time", "Part-time" to "Part-time", "Contract" to "Contract", "Internship" to "Internship")

    ModalBottomSheet(onDismissRequest = onDismiss) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 20.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text("Filters", style = MaterialTheme.typography.headlineSmall)

            Text("Job Type", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                empOptions.forEach { (value, label) ->
                    FilterChip(
                        selected = employmentType == value,
                        onClick = { employmentType = value },
                        label = { Text(label) }
                    )
                }
            }

            OutlinedTextField(
                value = location,
                onValueChange = { location = it },
                placeholder = { Text("Location (e.g. Panjim, Margao, Verna)", style = MaterialTheme.typography.bodyMedium) },
                textStyle = MaterialTheme.typography.bodyMedium,
                colors = kamaInputColors(),
                modifier = Modifier.fillMaxWidth().defaultMinSize(minHeight = 50.dp),
                shape = RoundedCornerShape(12.dp),
                singleLine = true
            )
            OutlinedTextField(
                value = category,
                onValueChange = { category = it },
                placeholder = { Text("Category (e.g. Hospitality, IT & Software)", style = MaterialTheme.typography.bodyMedium) },
                textStyle = MaterialTheme.typography.bodyMedium,
                colors = kamaInputColors(),
                modifier = Modifier.fillMaxWidth().defaultMinSize(minHeight = 50.dp),
                shape = RoundedCornerShape(12.dp),
                singleLine = true
            )
            OutlinedTextField(
                value = qualification,
                onValueChange = { qualification = it },
                placeholder = { Text("Qualification (e.g. B.Com, Graduate)", style = MaterialTheme.typography.bodyMedium) },
                textStyle = MaterialTheme.typography.bodyMedium,
                colors = kamaInputColors(),
                modifier = Modifier.fillMaxWidth().defaultMinSize(minHeight = 50.dp),
                shape = RoundedCornerShape(12.dp),
                singleLine = true
            )
            OutlinedTextField(
                value = experience,
                onValueChange = { experience = it },
                placeholder = { Text("Experience (e.g. 2 years)", style = MaterialTheme.typography.bodyMedium) },
                textStyle = MaterialTheme.typography.bodyMedium,
                colors = kamaInputColors(),
                modifier = Modifier.fillMaxWidth().defaultMinSize(minHeight = 50.dp),
                shape = RoundedCornerShape(12.dp),
                singleLine = true
            )
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                TextButton(onClick = onReset) { Text("Reset All") }
                Button(
                    onClick = {
                        onApply(
                            filters.copy(
                                location = location.trim().ifBlank { null },
                                category = category.trim().ifBlank { null },
                                qualification = qualification.trim().ifBlank { null },
                                experience = experience.trim().ifBlank { null },
                                employmentType = employmentType
                            )
                        )
                    },
                    shape = RoundedCornerShape(12.dp)
                ) {
                    Text("Apply Filters")
                }
            }
            Spacer(Modifier.height(16.dp))
        }
    }
}
