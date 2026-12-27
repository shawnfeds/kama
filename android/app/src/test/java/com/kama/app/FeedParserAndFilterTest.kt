package com.kama.app

import com.kama.app.data.local.ThemeMode
import com.kama.app.data.model.EditionFeed
import com.kama.app.data.model.JobVacancy
import com.kama.app.ui.viewmodel.BackNavigationTarget
import com.kama.app.ui.viewmodel.DatePreset
import com.kama.app.ui.viewmodel.FilterState
import com.kama.app.ui.viewmodel.KamaViewModel
import com.kama.app.ui.viewmodel.SortOrder
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class FeedParserAndFilterTest {

    private val json = Json { ignoreUnknownKeys = true }

    @Test
    fun parseEditionFeedFromSchemaJson() {
        val sample = """
            {
              "schemaVersion": "1.0.0",
              "edition": {
                "publicationDate": "2026-12-26",
                "totalPages": 14,
                "pagesProcessed": 14
              },
              "jobs": [
                {
                  "id": "job-1",
                  "adId": "ad-1",
                  "title": "Accountant",
                  "company": "Goa Resorts",
                  "location": "Panjim, Goa",
                  "category": "Finance & Accounts",
                  "salary": "Rs. 25,000 p.m.",
                  "salaryAvailable": true,
                  "isFresherFriendly": false,
                  "isWalkIn": true,
                  "publicationDate": "2026-12-26",
                  "newspaperSource": "O Heraldo",
                  "pageNumber": 10,
                  "sourceUrl": "https://epaper.heraldgoa.in/epaper/oheraldo/2026-12-26/page/10",
                  "ocrConfidence": 0.91
                }
              ]
            }
        """.trimIndent()

        val feed = json.decodeFromString<EditionFeed>(sample)
        assertEquals("2026-12-26", feed.edition.publicationDate)
        assertEquals(1, feed.jobs.size)
        assertEquals("Accountant", feed.jobs[0].title)
        assertTrue(feed.jobs[0].isWalkIn)
    }

    @Test
    fun filterAndSearchJobsWorkCorrectly() {
        val today = LocalDate.of(2026, 12, 26)
        val jobs = listOf(
            JobVacancy(
                id = "1", adId = "a1", title = "Accountant", company = "Mandovi Hotel",
                location = "Panjim, Goa", category = "Finance & Accounts",
                salary = "25000", salaryAvailable = true, isFresherFriendly = false, isWalkIn = false,
                publicationDate = "2026-12-26", sourceUrl = "https://epaper.heraldgoa.in/p10"
            ),
            JobVacancy(
                id = "2", adId = "a2", title = "Receptionist", company = "Calangute Inn",
                location = "Calangute, Goa", category = "Hospitality",
                salary = null, salaryAvailable = false, isFresherFriendly = true, isWalkIn = true,
                publicationDate = "2026-12-25", sourceUrl = "https://epaper.heraldgoa.in/p10"
            )
        )

        val walkInLast7 = KamaViewModel.applySearchFilterSort(
            jobs = jobs,
            query = "receptionist",
            filters = FilterState(datePreset = DatePreset.LAST_7_DAYS, walkInOnly = true, fresherOnly = true),
            sortOrder = SortOrder.LATEST_FIRST,
            latestDate = "2026-12-26",
            today = today
        )
        assertEquals(1, walkInLast7.size)
        assertEquals("2", walkInLast7[0].id)
    }

    @Test
    fun calendarDateValidationRejectsImpossibleDates() {
        assertTrue(KamaViewModel.isValidCalendarDate("2026-12-27"))
        org.junit.Assert.assertFalse(KamaViewModel.isValidCalendarDate("2026-02-30"))
        org.junit.Assert.assertFalse(KamaViewModel.isValidCalendarDate("2026-13-01"))
        org.junit.Assert.assertFalse(KamaViewModel.isValidCalendarDate("not-a-date"))
    }

    @Test
    fun themeModeStorageAndBackNavigationResolvePredictably() {
        assertEquals(ThemeMode.LIGHT, ThemeMode.fromStorage("light"))
        assertEquals(ThemeMode.DARK, ThemeMode.fromStorage("dark"))
        assertEquals(ThemeMode.SYSTEM, ThemeMode.fromStorage("system"))
        assertEquals(ThemeMode.SYSTEM, ThemeMode.fromStorage(null))

        assertEquals(BackNavigationTarget.CLOSE_DETAILS, KamaViewModel.resolveBackAction(hasSelectedJob = true, isOnHomeTab = false))
        assertEquals(BackNavigationTarget.CLOSE_DETAILS, KamaViewModel.resolveBackAction(hasSelectedJob = true, isOnHomeTab = true))
        assertEquals(BackNavigationTarget.RETURN_HOME, KamaViewModel.resolveBackAction(hasSelectedJob = false, isOnHomeTab = false))
        assertEquals(BackNavigationTarget.EXIT_APP, KamaViewModel.resolveBackAction(hasSelectedJob = false, isOnHomeTab = true))
    }
}
