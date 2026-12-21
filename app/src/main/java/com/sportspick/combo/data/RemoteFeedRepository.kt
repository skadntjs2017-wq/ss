package com.sportspick.combo.data

import com.sportspick.combo.model.MatchItem
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.HttpURLConnection
import java.net.URL
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

data class FeedPayload(
    val updatedAt: String,
    val source: String,
    val matches: List<MatchItem>
)

object RemoteFeedRepository {
    suspend fun fetchMatchesJson(feedUrl: String): Result<FeedPayload> = withContext(Dispatchers.IO) {
        runCatching {
            val trimmed = feedUrl.trim()
            require(trimmed.startsWith("https://") || trimmed.startsWith("http://")) {
                "올바른 GitHub Raw/Pages URL(https://...)을 입력해 주세요."
            }
            val conn = (URL(trimmed).openConnection() as HttpURLConnection).apply {
                requestMethod = "GET"
                connectTimeout = 10_000
                readTimeout = 12_000
                setRequestProperty("Accept", "application/json")
                setRequestProperty("User-Agent", "SportsPickPro-Android/2.0")
            }
            val code = conn.responseCode
            if (code !in 200..299) {
                throw IllegalStateException("서버 응답 오류 (HTTP $code)")
            }
            val body = BufferedReader(InputStreamReader(conn.inputStream, Charsets.UTF_8)).use { it.readText() }
            conn.disconnect()

            val fallbackTime = SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.KOREA).format(Date())
            val trimmedBody = body.trim()
            if (trimmedBody.startsWith("[")) {
                val arr = JSONArray(trimmedBody)
                val matches = ComboStorage.parseMatchesArray(arr)
                require(matches.isNotEmpty()) { "피드에 경기 데이터가 비어 있습니다." }
                FeedPayload(updatedAt = fallbackTime, source = "remote-json", matches = matches)
            } else {
                val obj = JSONObject(trimmedBody)
                val arr = obj.getJSONArray("matches")
                val matches = ComboStorage.parseMatchesArray(arr)
                require(matches.isNotEmpty()) { "피드에 경기 데이터가 비어 있습니다." }
                FeedPayload(
                    updatedAt = obj.optString("updatedAt", fallbackTime),
                    source = obj.optString("source", "remote-json"),
                    matches = matches
                )
            }
        }
    }
}
