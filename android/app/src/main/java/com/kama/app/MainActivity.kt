package com.kama.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.compose.animation.Crossfade
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.History
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Info
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.viewmodel.compose.viewModel
import com.kama.app.data.local.ThemeMode
import com.kama.app.data.model.JobVacancy
import com.kama.app.ui.screens.BookmarksScreen
import com.kama.app.ui.screens.HistoryScreen
import com.kama.app.ui.screens.HomeScreen
import com.kama.app.ui.screens.JobDetailScreen
import com.kama.app.ui.screens.SettingsAboutScreen
import com.kama.app.ui.theme.KamaTheme
import com.kama.app.ui.viewmodel.BackNavigationTarget
import com.kama.app.ui.viewmodel.KamaViewModel

private enum class KamaTab(val label: String) {
    HOME("Home"),
    SAVED("Saved"),
    HISTORY("History"),
    ABOUT("About")
}

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val app = application as KamaApplication
        setContent {
            val vm: KamaViewModel = viewModel(
                factory = KamaViewModel.factory(app.repository, app.updateManager, app.themeStore)
            )
            val state by vm.uiState.collectAsState()
            val useDarkTheme = when (state.themeMode) {
                ThemeMode.LIGHT -> false
                ThemeMode.DARK -> true
                ThemeMode.SYSTEM -> isSystemInDarkTheme()
            }

            KamaTheme(darkTheme = useDarkTheme) {
                var currentTab by remember { mutableStateOf(KamaTab.HOME) }
                var selectedJob by remember { mutableStateOf<JobVacancy?>(null) }
                val context = LocalContext.current

                val backTarget = KamaViewModel.resolveBackAction(
                    hasSelectedJob = selectedJob != null,
                    isOnHomeTab = currentTab == KamaTab.HOME
                )
                BackHandler(enabled = backTarget != BackNavigationTarget.EXIT_APP) {
                    when (backTarget) {
                        BackNavigationTarget.CLOSE_DETAILS -> selectedJob = null
                        BackNavigationTarget.RETURN_HOME -> currentTab = KamaTab.HOME
                        BackNavigationTarget.EXIT_APP -> Unit
                    }
                }

                Crossfade(targetState = selectedJob, label = "detailTransition") { activeJob ->
                    if (activeJob != null) {
                        JobDetailScreen(
                            job = activeJob,
                            isBookmarked = activeJob.id in state.bookmarkedIds,
                            onBack = { selectedJob = null },
                            onToggleBookmark = { vm.toggleBookmark(activeJob) }
                        )
                    } else {
                        Scaffold(
                            containerColor = MaterialTheme.colorScheme.background,
                            bottomBar = {
                                NavigationBar(containerColor = MaterialTheme.colorScheme.surface) {
                                    NavigationBarItem(
                                        selected = currentTab == KamaTab.HOME,
                                        onClick = { currentTab = KamaTab.HOME },
                                        icon = { Icon(Icons.Default.Home, contentDescription = null) },
                                        label = { Text(KamaTab.HOME.label) }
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
                                Crossfade(targetState = currentTab, label = "tabTransition") { tab ->
                                    when (tab) {
                                        KamaTab.HOME -> HomeScreen(
                                            state = state,
                                            onSearchChange = vm::setSearchQuery,
                                            onUpdateFilters = vm::updateFilters,
                                            onResetFilters = vm::resetFilters,
                                            onSortChange = vm::setSortOrder,
                                            onRefresh = vm::refresh,
                                            onLoadMore = vm::loadMoreJobs,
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
                                                currentTab = KamaTab.HOME
                                            },
                                            onSelectEditionDate = { date ->
                                                vm.loadEditionByDate(date)
                                                currentTab = KamaTab.HOME
                                            }
                                        )
                                        KamaTab.ABOUT -> SettingsAboutScreen(
                                            state = state,
                                            onThemeChange = vm::setThemeMode,
                                            onCheckUpdates = vm::checkForUpdates,
                                            onDownloadUpdate = { url, name, sha256Url ->
                                                vm.downloadAndInstallUpdate(context, url, name, sha256Url)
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
    }
}
