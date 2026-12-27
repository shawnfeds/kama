package com.kama.app.ui.viewmodel

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.kama.app.data.local.ThemeMode
import com.kama.app.data.local.ThemePreferenceStore
import com.kama.app.data.model.EditionIndexItem
import com.kama.app.data.model.JobVacancy
import com.kama.app.data.repository.JobRepository
import com.kama.app.update.UpdateCheckResult
import com.kama.app.update.UpdateManager
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.time.LocalDate

enum class SortOrder(val label: String) {
    LATEST_FIRST("Latest first"),
    OLDEST_FIRST("Oldest first"),
    RELEVANCE("Most relevant")
}

enum class DatePreset(val label: String) {
    LATEST("Latest"),
    TODAY("Today"),
    YESTERDAY("Yesterday"),
    LAST_7_DAYS("Last 7 days"),
    CUSTOM("Custom")
}

data class FilterState(
    val datePreset: DatePreset = DatePreset.LATEST,
    val customDate: String? = null,
    val location: String? = null,
    val category: String? = null,
    val experience: String? = null,
    val qualification: String? = null,
    val employmentType: String? = null,
    val fresherOnly: Boolean = false,
    val salaryOnly: Boolean = false,
    val walkInOnly: Boolean = false
) {
    val activeCount: Int
        get() = listOfNotNull(
            location,
            category,
            experience,
            qualification,
            employmentType,
            if (datePreset != DatePreset.LATEST) datePreset.name else null
        ).size + listOf(fresherOnly, salaryOnly, walkInOnly).count { it }
}

data class KamaUiState(
    val isLoading: Boolean = true,
    val isOffline: Boolean = false,
    val errorMessage: String? = null,
    val latestEditionDate: String? = null,
    val isTodayEditionAvailable: Boolean = true,
    val searchQuery: String = "",
    val filters: FilterState = FilterState(),
    val sortOrder: SortOrder = SortOrder.LATEST_FIRST,
    val jobs: List<JobVacancy> = emptyList(),
    val totalMatchingJobs: Int = 0,
    val hasMoreJobs: Boolean = false,
    val allCachedJobs: List<JobVacancy> = emptyList(),
    val editionIndex: List<EditionIndexItem> = emptyList(),
    val bookmarkedIds: Set<String> = emptySet(),
    val bookmarks: List<JobVacancy> = emptyList(),
    val updateState: UpdateCheckResult? = null,
    val isCheckingUpdate: Boolean = false,
    val isDownloadingUpdate: Boolean = false,
    val downloadProgress: Float? = null,
    val updateMessage: String? = null,
    val themeMode: ThemeMode = ThemeMode.SYSTEM
)

enum class BackNavigationTarget {
    CLOSE_DETAILS,
    RETURN_HOME,
    EXIT_APP
}

class KamaViewModel(
    private val repository: JobRepository,
    private val updateManager: UpdateManager,
    private val themeStore: ThemePreferenceStore? = null,
    private val todayProvider: () -> LocalDate = { LocalDate.now() }
) : ViewModel() {

    private val _searchQuery = MutableStateFlow("")
    private val _filters = MutableStateFlow(FilterState())
    private val _sortOrder = MutableStateFlow(SortOrder.LATEST_FIRST)
    private val _visibleLimit = MutableStateFlow(PAGE_SIZE)
    private val _themeMode = MutableStateFlow(themeStore?.getThemeMode() ?: ThemeMode.SYSTEM)
    private val _meta = MutableStateFlow(MetaState())

    private data class MetaState(
        val isLoading: Boolean = true,
        val isOffline: Boolean = false,
        val errorMessage: String? = null,
        val latestEditionDate: String? = null,
        val editionIndex: List<EditionIndexItem> = emptyList(),
        val updateState: UpdateCheckResult? = null,
        val isCheckingUpdate: Boolean = false,
        val isDownloadingUpdate: Boolean = false,
        val downloadProgress: Float? = null,
        val updateMessage: String? = null
    )

    val uiState: StateFlow<KamaUiState> = combine(
        repository.observeCachedJobs(),
        repository.observeBookmarks(),
        repository.observeBookmarkedIds(),
        _searchQuery,
        _filters,
        _sortOrder,
        _visibleLimit,
        _themeMode,
        _meta
    ) { values ->
        @Suppress("UNCHECKED_CAST")
        val allJobs = values[0] as List<JobVacancy>
        @Suppress("UNCHECKED_CAST")
        val bookmarks = values[1] as List<JobVacancy>
        @Suppress("UNCHECKED_CAST")
        val bookmarkedIds = values[2] as Set<String>
        val query = values[3] as String
        val filters = values[4] as FilterState
        val sort = values[5] as SortOrder
        val visibleLimit = values[6] as Int
        val themeMode = values[7] as ThemeMode
        val meta = values[8] as MetaState

        val todayStr = todayProvider().toString()
        val latestDate = meta.latestEditionDate ?: allJobs.maxOfOrNull { it.publicationDate }
        val filtered = applySearchFilterSort(allJobs, query, filters, sort, latestDate, todayProvider())
        val visibleJobs = filtered.take(visibleLimit)

        KamaUiState(
            isLoading = meta.isLoading,
            isOffline = meta.isOffline,
            errorMessage = meta.errorMessage,
            latestEditionDate = latestDate,
            isTodayEditionAvailable = latestDate == todayStr,
            searchQuery = query,
            filters = filters,
            sortOrder = sort,
            jobs = visibleJobs,
            totalMatchingJobs = filtered.size,
            hasMoreJobs = visibleJobs.size < filtered.size,
            allCachedJobs = allJobs,
            editionIndex = meta.editionIndex,
            bookmarkedIds = bookmarkedIds,
            bookmarks = bookmarks,
            updateState = meta.updateState,
            isCheckingUpdate = meta.isCheckingUpdate,
            isDownloadingUpdate = meta.isDownloadingUpdate,
            downloadProgress = meta.downloadProgress,
            updateMessage = meta.updateMessage,
            themeMode = themeMode
        )
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), KamaUiState())

    init {
        refresh()
    }

    fun refresh() {
        viewModelScope.launch {
            _meta.update { it.copy(isLoading = true, errorMessage = null) }
            val cached = repository.getCachedLatestEdition()
            if (cached != null) {
                _meta.update { it.copy(latestEditionDate = cached.edition.publicationDate) }
            }

            val feedResult = repository.refreshLatestFeed()
            val indexResult = repository.fetchEditionIndex()

            feedResult.fold(
                onSuccess = { loadResult ->
                    _visibleLimit.value = PAGE_SIZE
                    _meta.update {
                        it.copy(
                            isLoading = false,
                            isOffline = loadResult.isFromCache,
                            errorMessage = null,
                            latestEditionDate = loadResult.feed.edition.publicationDate,
                            editionIndex = indexResult.getOrDefault(it.editionIndex)
                        )
                    }
                },
                onFailure = { err ->
                    _meta.update {
                        it.copy(
                            isLoading = false,
                            isOffline = true,
                            errorMessage = if (cached == null) err.message else null,
                            editionIndex = indexResult.getOrDefault(it.editionIndex)
                        )
                    }
                }
            )
        }
    }

    fun loadEditionByDate(date: String) {
        if (!isValidCalendarDate(date)) {
            _meta.update {
                it.copy(isLoading = false, errorMessage = "Invalid calendar date: $date")
            }
            return
        }
        viewModelScope.launch {
            _meta.update { it.copy(isLoading = true, errorMessage = null) }
            val result = repository.loadEditionForDate(date)
            result.fold(
                onSuccess = { loadResult ->
                    _visibleLimit.value = PAGE_SIZE
                    _filters.update { f -> f.copy(datePreset = DatePreset.CUSTOM, customDate = date) }
                    _meta.update {
                        it.copy(
                            isLoading = false,
                            isOffline = loadResult.isFromCache,
                            errorMessage = null
                        )
                    }
                },
                onFailure = { err ->
                    _meta.update {
                        it.copy(isLoading = false, errorMessage = err.message ?: "Edition unavailable")
                    }
                }
            )
        }
    }

    fun loadMoreJobs() {
        _visibleLimit.update { it + PAGE_SIZE }
    }

    fun setSearchQuery(query: String) {
        _searchQuery.value = query
        _visibleLimit.value = PAGE_SIZE
    }

    fun updateFilters(transform: (FilterState) -> FilterState) {
        _filters.update(transform)
        _visibleLimit.value = PAGE_SIZE
    }

    fun resetFilters() {
        _filters.value = FilterState()
        _searchQuery.value = ""
        _visibleLimit.value = PAGE_SIZE
    }

    fun setSortOrder(order: SortOrder) {
        _sortOrder.value = order
        _visibleLimit.value = PAGE_SIZE
    }

    fun toggleBookmark(job: JobVacancy) {
        viewModelScope.launch { repository.toggleBookmark(job) }
    }

    fun removeBookmark(jobId: String) {
        viewModelScope.launch { repository.removeBookmark(jobId) }
    }

    fun setThemeMode(mode: ThemeMode) {
        _themeMode.value = mode
        themeStore?.setThemeMode(mode)
    }

    fun checkForUpdates() {
        viewModelScope.launch {
            _meta.update { it.copy(isCheckingUpdate = true, updateMessage = null) }
            val result = updateManager.checkForUpdate()
            _meta.update { it.copy(isCheckingUpdate = false, updateState = result) }
        }
    }

    fun downloadAndInstallUpdate(
        context: Context,
        url: String,
        fileName: String,
        sha256AssetUrl: String? = null
    ) {
        viewModelScope.launch {
            _meta.update { it.copy(isDownloadingUpdate = true, downloadProgress = 0f, updateMessage = null) }
            val res = updateManager.downloadApk(
                context = context,
                downloadUrl = url,
                fileName = fileName,
                sha256AssetUrl = sha256AssetUrl,
                onProgress = { progress ->
                    _meta.update { it.copy(downloadProgress = progress) }
                }
            )
            res.fold(
                onSuccess = { file ->
                    _meta.update { it.copy(isDownloadingUpdate = false, downloadProgress = 1f) }
                    val launchRes = updateManager.launchPackageInstaller(context, file)
                    launchRes.onFailure { err ->
                        _meta.update {
                            it.copy(updateMessage = err.message ?: "Unable to launch installer")
                        }
                    }
                },
                onFailure = { err ->
                    _meta.update {
                        it.copy(
                            isDownloadingUpdate = false,
                            downloadProgress = null,
                            updateMessage = err.message ?: "Download failed"
                        )
                    }
                }
            )
        }
    }

    fun dismissUpdateDialog() {
        _meta.update { it.copy(updateState = null, downloadProgress = null, updateMessage = null) }
    }

    companion object {
        const val PAGE_SIZE = 10

        fun isValidCalendarDate(raw: String): Boolean =
            runCatching {
                LocalDate.parse(raw.trim())
                true
            }.getOrDefault(false)

        fun resolveBackAction(hasSelectedJob: Boolean, isOnHomeTab: Boolean): BackNavigationTarget =
            when {
                hasSelectedJob -> BackNavigationTarget.CLOSE_DETAILS
                !isOnHomeTab -> BackNavigationTarget.RETURN_HOME
                else -> BackNavigationTarget.EXIT_APP
            }
        fun applySearchFilterSort(
            jobs: List<JobVacancy>,
            query: String,
            filters: FilterState,
            sortOrder: SortOrder,
            latestDate: String?,
            today: LocalDate
        ): List<JobVacancy> {
            val q = query.trim().lowercase()
            val todayStr = today.toString()
            val yesterdayStr = today.minusDays(1).toString()
            val sevenDaysAgoStr = today.minusDays(6).toString()

            val filtered = jobs.filter { job ->
                val dateOk = when (filters.datePreset) {
                    DatePreset.LATEST -> latestDate == null || job.publicationDate == latestDate
                    DatePreset.TODAY -> job.publicationDate == todayStr
                    DatePreset.YESTERDAY -> job.publicationDate == yesterdayStr
                    DatePreset.LAST_7_DAYS -> job.publicationDate >= sevenDaysAgoStr
                    DatePreset.CUSTOM -> filters.customDate == null || job.publicationDate == filters.customDate
                }
                val locOk = filters.location == null ||
                    (job.location?.contains(filters.location, ignoreCase = true) == true)
                val catOk = filters.category == null ||
                    job.category.equals(filters.category, ignoreCase = true)
                val expOk = filters.experience == null ||
                    (job.experience?.contains(filters.experience, ignoreCase = true) == true)
                val qualOk = filters.qualification == null ||
                    (job.qualification?.contains(filters.qualification, ignoreCase = true) == true)
                val empOk = filters.employmentType == null ||
                    (job.employmentType?.equals(filters.employmentType, ignoreCase = true) == true)
                val fresherOk = !filters.fresherOnly || job.isFresherFriendly
                val salaryOk = !filters.salaryOnly || job.salaryAvailable
                val walkInOk = !filters.walkInOnly || job.isWalkIn

                val queryOk = q.isEmpty() || listOfNotNull(
                    job.title,
                    job.company,
                    job.location,
                    job.category,
                    job.qualification,
                    job.description
                ).any { it.lowercase().contains(q) }

                dateOk && locOk && catOk && expOk && qualOk && empOk && fresherOk && salaryOk && walkInOk && queryOk
            }

            return when (sortOrder) {
                SortOrder.LATEST_FIRST -> filtered.sortedWith(
                    compareByDescending<JobVacancy> { it.publicationDate }.thenBy { it.id }
                )
                SortOrder.OLDEST_FIRST -> filtered.sortedWith(
                    compareBy<JobVacancy> { it.publicationDate }.thenBy { it.id }
                )
                SortOrder.RELEVANCE -> if (q.isEmpty()) {
                    filtered
                } else {
                    filtered.sortedByDescending { job ->
                        var score = 0
                        if (job.title.lowercase().contains(q)) score += 3
                        if (job.company?.lowercase()?.contains(q) == true) score += 2
                        if (job.location?.lowercase()?.contains(q) == true) score += 1
                        score
                    }
                }
            }
        }

        fun factory(
            repository: JobRepository,
            updateManager: UpdateManager,
            themeStore: ThemePreferenceStore? = null
        ): ViewModelProvider.Factory =
            object : ViewModelProvider.Factory {
                @Suppress("UNCHECKED_CAST")
                override fun <T : ViewModel> create(modelClass: Class<T>): T {
                    return KamaViewModel(repository, updateManager, themeStore) as T
                }
            }
    }
}
