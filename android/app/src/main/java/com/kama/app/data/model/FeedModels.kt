package com.kama.app.data.model

import kotlinx.serialization.Serializable

@Serializable
data class EditionFeed(
    val schemaVersion: String,
    val generatedAt: String = "",
    val source: FeedSource = FeedSource(),
    val edition: EditionMetadata,
    val metrics: FeedMetrics = FeedMetrics(),
    val advertisements: List<AdBlock> = emptyList(),
    val jobs: List<JobVacancy> = emptyList()
)

@Serializable
data class FeedSource(
    val name: String = "O Heraldo",
    val edition: String = "Goa",
    val baseUrl: String = "https://epaper.heraldgoa.in",
    val editionUrl: String = "",
    val redistributionMode: String = "metadata_with_source_link"
)

@Serializable
data class EditionMetadata(
    val publicationDate: String,
    val editionLabel: String = "",
    val detectedAt: String = "",
    val processedAt: String = "",
    val totalPages: Int = 0,
    val pagesProcessed: Int = 0,
    val jobPagesDetected: List<Int> = emptyList(),
    val status: String = "complete"
)

@Serializable
data class FeedMetrics(
    val pagesProcessed: Int = 0,
    val adsDetected: Int = 0,
    val adsClassifiedJob: Int = 0,
    val adsExcludedNonJob: Int = 0,
    val adsMarkedReview: Int = 0,
    val vacanciesExtracted: Int = 0,
    val duplicatesIdentified: Int = 0,
    val lowConfidenceCount: Int = 0,
    val errors: List<String> = emptyList()
)

@Serializable
data class AdBlock(
    val adId: String,
    val pageNumber: Int,
    val sourceUrl: String,
    val sectionHeading: String? = null,
    val cropPath: String? = null,
    val thumbnailPath: String? = null,
    val rawText: String? = null,
    val ocrConfidence: Double = 0.0,
    val detectionConfidence: Double = 0.0,
    val classificationConfidence: Double = 0.0,
    val extractionConfidence: Double = 0.0,
    val adCategory: String = "uncertain_review",
    val reviewStatus: String = "confirmed",
    val firstSeenDate: String = "",
    val lastSeenDate: String = "",
    val publicationDates: List<String> = emptyList(),
    val occurrenceCount: Int = 1,
    val fingerprint: String = ""
)

@Serializable
data class JobVacancy(
    val id: String,
    val adId: String,
    val title: String,
    val company: String? = null,
    val location: String? = null,
    val category: String = "General",
    val experience: String? = null,
    val qualification: String? = null,
    val salary: String? = null,
    val salaryAvailable: Boolean = false,
    val employmentType: String? = null,
    val isFresherFriendly: Boolean = false,
    val isWalkIn: Boolean = false,
    val walkInDetails: String? = null,
    val description: String = "",
    val responsibilities: List<String> = emptyList(),
    val requirements: List<String> = emptyList(),
    val contactPhone: List<String> = emptyList(),
    val contactEmail: List<String> = emptyList(),
    val applicationDeadline: String? = null,
    val publicationDate: String,
    val newspaperSource: String = "O Heraldo",
    val pageNumber: Int = 1,
    val sourceUrl: String,
    val adCropRef: String? = null,
    val thumbnailRef: String? = null,
    val ocrConfidence: Double = 0.0,
    val isLowConfidence: Boolean = false,
    val adCategory: String = "job_vacancy",
    val detectionConfidence: Double = 0.0,
    val classificationConfidence: Double = 0.0,
    val extractionConfidence: Double = 0.0,
    val reviewStatus: String = "confirmed",
    val firstSeenDate: String = "",
    val lastSeenDate: String = "",
    val publicationDates: List<String> = emptyList(),
    val occurrenceCount: Int = 1
)

@Serializable
data class EditionIndex(
    val schemaVersion: String = "1.0.0",
    val updatedAt: String = "",
    val latestPublicationDate: String? = null,
    val editions: List<EditionIndexItem> = emptyList()
)

@Serializable
data class EditionIndexItem(
    val publicationDate: String,
    val file: String,
    val jobCount: Int = 0,
    val adCount: Int = 0,
    val status: String = "complete"
)

data class GitHubReleaseInfo(
    val tagName: String,
    val versionName: String,
    val releaseNotes: String,
    val publishedAt: String,
    val apkDownloadUrl: String?,
    val apkFileName: String?,
    val sha256AssetUrl: String? = null
)
