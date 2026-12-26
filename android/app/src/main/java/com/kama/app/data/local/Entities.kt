package com.kama.app.data.local

import androidx.room.Entity
import androidx.room.PrimaryKey
import com.kama.app.data.model.JobVacancy
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

private val entityJson = Json { ignoreUnknownKeys = true }

@Entity(tableName = "cached_jobs")
data class CachedJobEntity(
    @PrimaryKey val id: String,
    val publicationDate: String,
    val payloadJson: String,
    val cachedAtMillis: Long
) {
    fun toDomain(): JobVacancy = entityJson.decodeFromString(payloadJson)

    companion object {
        fun fromDomain(job: JobVacancy, cachedAtMillis: Long): CachedJobEntity =
            CachedJobEntity(
                id = job.id,
                publicationDate = job.publicationDate,
                payloadJson = entityJson.encodeToString(job),
                cachedAtMillis = cachedAtMillis
            )
    }
}

@Entity(tableName = "cached_editions")
data class CachedEditionEntity(
    @PrimaryKey val publicationDate: String,
    val feedJson: String,
    val cachedAtMillis: Long
)

@Entity(tableName = "bookmarks")
data class BookmarkEntity(
    @PrimaryKey val jobId: String,
    val publicationDate: String,
    val jobJson: String,
    val savedAtMillis: Long
) {
    fun toDomain(): JobVacancy = entityJson.decodeFromString(jobJson)

    companion object {
        fun fromDomain(job: JobVacancy, savedAtMillis: Long): BookmarkEntity =
            BookmarkEntity(
                jobId = job.id,
                publicationDate = job.publicationDate,
                jobJson = entityJson.encodeToString(job),
                savedAtMillis = savedAtMillis
            )
    }
}
