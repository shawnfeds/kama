package com.kama.app

import android.app.Application
import com.kama.app.data.local.KamaDatabase
import com.kama.app.data.local.ThemePreferenceStore
import com.kama.app.data.remote.KamaApiClient
import com.kama.app.data.repository.JobRepository
import com.kama.app.update.UpdateManager

class KamaApplication : Application() {
    val database by lazy { KamaDatabase.getInstance(this) }
    val themeStore by lazy { ThemePreferenceStore(this) }
    val apiClient by lazy { KamaApiClient() }
    val repository by lazy {
        JobRepository(database.jobDao(), database.bookmarkDao(), apiClient)
    }
    val updateManager by lazy { UpdateManager(apiClient) }
}
