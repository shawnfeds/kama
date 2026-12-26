package com.kama.app.ui.screens

import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Sort
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.BookmarkBorder
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Tune
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.kama.app.data.model.JobVacancy
import com.kama.app.ui.viewmodel.FilterState
import com.kama.app.ui.viewmodel.KamaUiState
import com.kama.app.ui.viewmodel.SortOrder

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HomeScreen(
    state: KamaUiState,
    onSearchChange: (String) -> Unit,
    onUpdateFilters: ((FilterState) -> FilterState) -> Unit,
    onResetFilters: () -> Unit,
    onSortChange: (SortOrder) -> Unit,
    onRefresh: () -> Unit,
    onJobClick: (JobVacancy) -> Unit,
    onToggleBookmark: (JobVacancy) -> Unit
) {
    var showFilterSheet by remember { mutableStateOf(false) }
    var showSortMenu by remember { mutableStateOf(false) }

    Column(modifier = Modifier.fillMaxSize()) {
        TopAppBar(
            title = {
                Column {
                    Text("kāma", style = MaterialTheme.typography.headlineSmall)
                    Text(
                        "Goa's daily job listings",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            },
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

        // Search Bar
        OutlinedTextField(
            value = state.searchQuery,
            onValueChange = onSearchChange,
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 6.dp),
            placeholder = { Text("Search title, company, location, qualification...") },
            leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
            trailingIcon = {
                if (state.searchQuery.isNotEmpty()) {
                    IconButton(onClick = { onSearchChange("") }) {
                        Icon(Icons.Default.Close, contentDescription = "Clear search")
                    }
                }
            },
            singleLine = true
        )

        // Quick Filter Chips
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

        // Newspaper Availability / Offline Banner
        if (state.isOffline) {
            Surface(
                color = MaterialTheme.colorScheme.surfaceVariant,
                modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
                shape = MaterialTheme.shapes.small
            ) {
                Text(
                    "Offline mode — showing cached listings.",
                    modifier = Modifier.padding(10.dp),
                    style = MaterialTheme.typography.labelMedium
                )
            }
        }

        if (!state.isTodayEditionAvailable && state.latestEditionDate != null) {
            Surface(
                color = MaterialTheme.colorScheme.primaryContainer,
                modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp),
                shape = MaterialTheme.shapes.small
            ) {
                Text(
                    "Today's O Heraldo edition is not yet available. Showing latest edition: ${state.latestEditionDate}.",
                    modifier = Modifier.padding(10.dp),
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onPrimaryContainer
                )
            }
        }

        // Main Content
        when {
            state.isLoading && state.jobs.isEmpty() -> {
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator()
                }
            }
            state.errorMessage != null && state.jobs.isEmpty() -> {
                Box(Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Text(state.errorMessage, style = MaterialTheme.typography.bodyMedium)
                        Spacer(Modifier.height(12.dp))
                        Button(onClick = onRefresh) { Text("Retry") }
                    }
                }
            }
            state.jobs.isEmpty() -> {
                Box(Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Text(
                            "No matching job listings found.",
                            style = MaterialTheme.typography.titleMedium
                        )
                        Spacer(Modifier.height(8.dp))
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
                    items(state.jobs, key = { it.id }) { job ->
                        JobCard(
                            job = job,
                            isBookmarked = job.id in state.bookmarkedIds,
                            onClick = { onJobClick(job) },
                            onToggleBookmark = { onToggleBookmark(job) }
                        )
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

@Composable
fun JobCard(
    job: JobVacancy,
    isBookmarked: Boolean,
    onClick: () -> Unit,
    onToggleBookmark: () -> Unit
) {
    ElevatedCard(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick)
    ) {
        Column(modifier = Modifier.padding(16.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Top
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = job.title,
                        style = MaterialTheme.typography.titleMedium,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis
                    )
                    if (!job.company.isNullOrBlank()) {
                        Text(
                            text = job.company,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
                IconButton(onClick = onToggleBookmark) {
                    Icon(
                        imageVector = if (isBookmarked) Icons.Default.Bookmark else Icons.Default.BookmarkBorder,
                        contentDescription = if (isBookmarked) "Remove bookmark" else "Save job",
                        tint = if (isBookmarked) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }

            Spacer(Modifier.height(6.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    text = job.location ?: "Goa",
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.primary,
                    fontWeight = FontWeight.Medium
                )
                Text("•", style = MaterialTheme.typography.labelMedium)
                Text(job.category, style = MaterialTheme.typography.labelMedium)
                Text("•", style = MaterialTheme.typography.labelMedium)
                Text(job.publicationDate, style = MaterialTheme.typography.labelMedium)
            }

            if (!job.salary.isNullOrBlank()) {
                Spacer(Modifier.height(4.dp))
                Text(
                    text = "Salary: ${job.salary}",
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.Medium
                )
            }

            val badges = buildList {
                if (job.isWalkIn) add("Walk-in")
                if (job.isFresherFriendly) add("Fresher friendly")
                job.employmentType?.let { add(it) }
            }
            if (badges.isNotEmpty()) {
                Spacer(Modifier.height(8.dp))
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    badges.forEach { badge ->
                        SuggestionChip(onClick = {}, label = { Text(badge) })
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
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

    ModalBottomSheet(onDismissRequest = onDismiss) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 20.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            Text("Filter Listings", style = MaterialTheme.typography.titleMedium)
            OutlinedTextField(
                value = location,
                onValueChange = { location = it },
                label = { Text("Location (e.g. Panjim, Margao, Verna)") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true
            )
            OutlinedTextField(
                value = category,
                onValueChange = { category = it },
                label = { Text("Category (e.g. Hospitality, IT & Software)") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true
            )
            OutlinedTextField(
                value = qualification,
                onValueChange = { qualification = it },
                label = { Text("Qualification (e.g. B.Com, Graduate)") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true
            )
            OutlinedTextField(
                value = experience,
                onValueChange = { experience = it },
                label = { Text("Experience (e.g. 2 years)") },
                modifier = Modifier.fillMaxWidth(),
                singleLine = true
            )
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                TextButton(onClick = onReset) { Text("Reset All") }
                Button(onClick = {
                    onApply(
                        filters.copy(
                            location = location.trim().ifBlank { null },
                            category = category.trim().ifBlank { null },
                            qualification = qualification.trim().ifBlank { null },
                            experience = experience.trim().ifBlank { null }
                        )
                    )
                }) {
                    Text("Apply Filters")
                }
            }
            Spacer(Modifier.height(16.dp))
        }
    }
}
