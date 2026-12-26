package com.kama.app.data.local

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase

@Database(
    entities = [CachedJobEntity::class, CachedEditionEntity::class, BookmarkEntity::class],
    version = 1,
    exportSchema = false
)
abstract class KamaDatabase : RoomDatabase() {
    abstract fun jobDao(): JobDao
    abstract fun bookmarkDao(): BookmarkDao

    companion object {
        @Volatile
        private var INSTANCE: KamaDatabase? = null

        fun getInstance(context: Context): KamaDatabase {
            return INSTANCE ?: synchronized(this) {
                INSTANCE ?: Room.databaseBuilder(
                    context.applicationContext,
                    KamaDatabase::class.java,
                    "kama_database.db"
                ).build().also { INSTANCE = it }
            }
        }
    }
}
