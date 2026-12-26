package com.kama.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.History
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Work
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.viewmodel.compose.viewModel
import com.kama.app.data.model.JobVacancy
import com.kama.app.ui.screens.BookmarksScreen
import com.kama.app.ui.screens.HistoryScreen
import com.kama.app.ui.screens.HomeScreen
import com.kama.app.ui.screens.JobDetailScreen
import com.kama.app.ui.screens.SettingsAboutScreen
import com.kama.app.ui.theme.KamaTheme
import com.kama.app.ui.viewmodel.KamaViewModel

private enum class KamaTab(val label: String) {
    JOBS("Jobs"),
    SAVED("Saved"),
    HISTORY("History"),
    ABOUT("About")
}

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val app = application as KamaApplication
        setContent {
            KamaTheme {
                val vm: KamaViewModel = viewModel(
                    factory = KamaViewModel.factory(app.repository, app.updateManager)
                )
                val state by vm.uiState.collectAsState()
                var currentTab by remember { mutableStateOf(KamaTab.JOBS) }
                var selectedJob by remember { mutableStateOf<JobVacancy?>(null) }
                val context = LocalContext.current

                val activeJob = selectedJob
                if (activeJob != null) {
                    JobDetailScreen(
                        job = activeJob,
                        isBookmarked = activeJob.id in state.bookmarkedIds,
                        onBack = { selectedJob = null },
                        onToggleBookmark = { vm.toggleBookmark(activeJob) }
                    )
                } else {
                    Scaffold(
                        bottomBar = {
                            NavigationBar {
                                NavigationBarItem(
                                    selected = currentTab == KamaTab.JOBS,
                                    onClick = { currentTab = KamaTab.JOBS },
                                    icon = { Icon(Icons.Default.Work, contentDescription = null) },
                                    label = { Text(KamaTab.JOBS.label) }
                                )
                                NavigationBarItem(
                                    selected = currentTab == KamaTab.SAVED,
                                    onClick = { currentTab = KamaTab.SAVED },
                                    icon = { Icon(Icons.Default.Bookmark, contentDescription = null) },
                                    label = { Text(KamaTab.SAVED.label) }
                                )
                                NavigationBarItem(
                                    selected = currentTab == KamaTab.HISTORY,
                                    onClick = { currentTab = KamaTab.HISTORY },
                                    icon = { Icon(Icons.Default.History, contentDescription = null) },
                                    label = { Text(KamaTab.HISTORY.label) }
                                )
                                NavigationBarItem(
                                    selected = currentTab == KamaTab.ABOUT,
                                    onClick = { currentTab = KamaTab.ABOUT },
                                    icon = { Icon(Icons.Default.Info, contentDescription = null) },
                                    label = { Text(KamaTab.ABOUT.label) }
                                )
                            }
                        }
                    ) { innerPadding ->
                        Box(modifier = Modifier.padding(innerPadding)) {
                            when (currentTab) {
                                KamaTab.JOBS -> HomeScreen(
                                    state = state,
                                    onSearchChange = vm::setSearchQuery,
                                    onUpdateFilters = vm::updateFilters,
                                    onResetFilters = vm::resetFilters,
                                    onSortChange = vm::setSortOrder,
                                    onRefresh = vm::refresh,
                                    onJobClick = { selectedJob = it },
                                    onToggleBookmark = vm::toggleBookmark
                                )
                                KamaTab.SAVED -> BookmarksScreen(
                                    bookmarks = state.bookmarks,
                                    onJobClick = { selectedJob = it },
                                    onRemoveBookmark = vm::removeBookmark
                                )
                                KamaTab.HISTORY -> HistoryScreen(
                                    state = state,
                                    onSelectPreset = { preset ->
                                        vm.updateFilters { it.copy(datePreset = preset) }
                                        currentTab = KamaTab.JOBS
                                    },
                                    onSelectEditionDate = { date ->
                                        vm.loadEditionByDate(date)
                                        currentTab = KamaTab.JOBS
                                    }
                                )
                                KamaTab.ABOUT -> SettingsAboutScreen(
                                    state = state,
                                    onCheckUpdates = vm::checkForUpdates,
                                    onDownloadUpdate = { url, name ->
                                        vm.downloadAndInstallUpdate(context, url, name)
                                    },
                                    onDismissUpdate = vm::dismissUpdateDialog
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}
