package com.kama.app.data.local

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Transaction
import kotlinx.coroutines.flow.Flow

@Dao
interface JobDao {
    @Query("SELECT * FROM cached_jobs ORDER BY publicationDate DESC, id ASC")
    fun observeAllJobs(): Flow<List<CachedJobEntity>>

    @Query("SELECT * FROM cached_jobs WHERE publicationDate = :date ORDER BY id ASC")
    suspend fun getJobsByDate(date: String): List<CachedJobEntity>

    @Query("SELECT * FROM cached_editions ORDER BY publicationDate DESC LIMIT 1")
    suspend fun getLatestEdition(): CachedEditionEntity?

    @Query("SELECT * FROM cached_editions WHERE publicationDate = :date LIMIT 1")
    suspend fun getEditionByDate(date: String): CachedEditionEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertEdition(edition: CachedEditionEntity)

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertJobs(jobs: List<CachedJobEntity>)

    @Query("DELETE FROM cached_jobs WHERE publicationDate = :date")
    suspend fun deleteJobsForDate(date: String)

    @Transaction
    suspend fun replaceEditionJobs(edition: CachedEditionEntity, jobs: List<CachedJobEntity>) {
        upsertEdition(edition)
        deleteJobsForDate(edition.publicationDate)
        if (jobs.isNotEmpty()) {
            upsertJobs(jobs)
        }
    }
}

@Dao
interface BookmarkDao {
    @Query("SELECT * FROM bookmarks ORDER BY savedAtMillis DESC")
    fun observeBookmarks(): Flow<List<BookmarkEntity>>

    @Query("SELECT jobId FROM bookmarks")
    fun observeBookmarkedIds(): Flow<List<String>>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertBookmark(bookmark: BookmarkEntity)

    @Query("DELETE FROM bookmarks WHERE jobId = :jobId")
    suspend fun deleteBookmark(jobId: String)

    @Query("SELECT EXISTS(SELECT 1 FROM bookmarks WHERE jobId = :jobId)")
    suspend fun isBookmarked(jobId: String): Boolean
}
