package com.kama.app.data.repository

import com.kama.app.data.local.BookmarkDao
import com.kama.app.data.local.BookmarkEntity
import com.kama.app.data.local.CachedEditionEntity
import com.kama.app.data.local.CachedJobEntity
import com.kama.app.data.local.JobDao
import com.kama.app.data.model.EditionFeed
import com.kama.app.data.model.EditionIndexItem
import com.kama.app.data.model.JobVacancy
import com.kama.app.data.remote.KamaApiClient
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

data class FeedLoadResult(
    val feed: EditionFeed,
    val isFromCache: Boolean
)

class JobRepository(
    private val jobDao: JobDao,
    private val bookmarkDao: BookmarkDao,
    private val apiClient: KamaApiClient
) {
    private val json = Json { ignoreUnknownKeys = true }

    fun observeCachedJobs(): Flow<List<JobVacancy>> =
        jobDao.observeAllJobs().map { list -> list.map { it.toDomain() } }

    fun observeBookmarks(): Flow<List<JobVacancy>> =
        bookmarkDao.observeBookmarks().map { list -> list.map { it.toDomain() } }

    fun observeBookmarkedIds(): Flow<Set<String>> =
        bookmarkDao.observeBookmarkedIds().map { it.toSet() }

    suspend fun getCachedLatestEdition(): EditionFeed? {
        val cached = jobDao.getLatestEdition() ?: return null
        return runCatching { json.decodeFromString<EditionFeed>(cached.feedJson) }.getOrNull()
    }

    suspend fun refreshLatestFeed(): Result<FeedLoadResult> {
        val result = apiClient.fetchLatestFeed()
        result.onSuccess { feed ->
            cacheEditionFeed(feed)
            return Result.success(FeedLoadResult(feed = feed, isFromCache = false))
        }
        val cached = getCachedLatestEdition()
        if (cached != null) {
            return Result.success(FeedLoadResult(feed = cached, isFromCache = true))
        }
        return Result.failure(result.exceptionOrNull() ?: IllegalStateException("Unable to load latest feed"))
    }

    suspend fun loadEditionForDate(date: String): Result<FeedLoadResult> {
        val remote = apiClient.fetchEditionFeed(date)
        remote.onSuccess { feed ->
            cacheEditionFeed(feed)
            return Result.success(FeedLoadResult(feed = feed, isFromCache = false))
        }
        val cached = jobDao.getEditionByDate(date)
        if (cached != null) {
            val parsed = runCatching { json.decodeFromString<EditionFeed>(cached.feedJson) }.getOrNull()
            if (parsed != null) {
                return Result.success(FeedLoadResult(feed = parsed, isFromCache = true))
            }
        }
        return Result.failure(remote.exceptionOrNull() ?: IllegalStateException("Edition $date unavailable"))
    }

    private suspend fun cacheEditionFeed(feed: EditionFeed) {
        val now = System.currentTimeMillis()
        val editionEntity = CachedEditionEntity(
            publicationDate = feed.edition.publicationDate,
            feedJson = json.encodeToString(feed),
            cachedAtMillis = now
        )
        val jobEntities = feed.jobs.map { CachedJobEntity.fromDomain(it, now) }
        jobDao.replaceEditionJobs(editionEntity, jobEntities)
    }

    suspend fun fetchEditionIndex(): Result<List<EditionIndexItem>> =
        apiClient.fetchEditionIndex().map { it.editions }

    suspend fun toggleBookmark(job: JobVacancy) {
        if (bookmarkDao.isBookmarked(job.id)) {
            bookmarkDao.deleteBookmark(job.id)
        } else {
            bookmarkDao.insertBookmark(BookmarkEntity.fromDomain(job, System.currentTimeMillis()))
        }
    }

    suspend fun removeBookmark(jobId: String) {
        bookmarkDao.deleteBookmark(jobId)
    }
}
