package com.sportspick.combo.data

import android.content.Context
import com.sportspick.combo.model.ComboStatus
import com.sportspick.combo.model.MatchItem
import com.sportspick.combo.model.PickOption
import com.sportspick.combo.model.PickStyle
import com.sportspick.combo.model.SavedCombo
import com.sportspick.combo.model.SlipLeg
import org.json.JSONArray
import org.json.JSONObject

class ComboStorage(context: Context) {
    private val prefs = context.getSharedPreferences("sportspick_prefs", Context.MODE_PRIVATE)

    fun loadMatches(): List<MatchItem> {
        val raw = prefs.getString(KEY_MATCHES, null) ?: return SampleData.initialMatches()
        return runCatching {
            val arr = JSONArray(raw)
            val list = parseMatchesArray(arr)
            if (list.isEmpty()) SampleData.initialMatches() else list
        }.getOrElse { SampleData.initialMatches() }
    }

    fun saveMatches(matches: List<MatchItem>) {
        val arr = JSONArray()
        matches.forEach { m ->
            val obj = JSONObject()
            obj.put("id", m.id)
            obj.put("league", m.league)
            obj.put("kickoff", m.kickoff)
            obj.put("dateLabel", m.dateLabel)
            obj.put("homeTeam", m.homeTeam)
            obj.put("awayTeam", m.awayTeam)
            obj.put("summary", m.summary)
            val picksArr = JSONArray()
            m.picks.forEach { p ->
                val pObj = JSONObject()
                pObj.put("id", p.id)
                pObj.put("label", p.label)
                pObj.put("odds", p.odds)
                pObj.put("style", p.style.name)
                pObj.put("note", p.note)
                pObj.put("risk", p.risk)
                picksArr.put(pObj)
            }
            obj.put("picks", picksArr)
            arr.put(obj)
        }
        prefs.edit().putString(KEY_MATCHES, arr.toString()).apply()
    }

    fun loadSavedCombos(): List<SavedCombo> {
        val raw = prefs.getString(KEY_SAVED_COMBOS, null) ?: return emptyList()
        return runCatching {
            val arr = JSONArray(raw)
            val list = mutableListOf<SavedCombo>()
            for (i in 0 until arr.length()) {
                val obj = arr.getJSONObject(i)
                val legsArr = obj.optJSONArray("legs") ?: JSONArray()
                val legs = mutableListOf<SlipLeg>()
                for (j in 0 until legsArr.length()) {
                    val l = legsArr.getJSONObject(j)
                    legs.add(
                        SlipLeg(
                            matchId = l.getString("matchId"),
                            matchTitle = l.getString("matchTitle"),
                            league = l.optString("league", ""),
                            kickoff = l.optString("kickoff", ""),
                            pickId = l.getString("pickId"),
                            pickLabel = l.getString("pickLabel"),
                            odds = l.getDouble("odds"),
                            style = runCatching { PickStyle.valueOf(l.optString("style", "BALANCED")) }.getOrDefault(PickStyle.BALANCED),
                            note = l.optString("note", ""),
                            risk = l.optString("risk", "")
                        )
                    )
                }
                list.add(
                    SavedCombo(
                        id = obj.getString("id"),
                        title = obj.getString("title"),
                        createdAt = obj.getString("createdAt"),
                        legs = legs,
                        totalOdds = obj.getDouble("totalOdds"),
                        stake = obj.getLong("stake"),
                        status = runCatching { ComboStatus.valueOf(obj.getString("status")) }.getOrDefault(ComboStatus.PENDING),
                        memo = obj.optString("memo", "")
                    )
                )
            }
            list
        }.getOrElse { emptyList() }
    }

    fun saveSavedCombos(combos: List<SavedCombo>) {
        val arr = JSONArray()
        combos.forEach { c ->
            val obj = JSONObject()
            obj.put("id", c.id)
            obj.put("title", c.title)
            obj.put("createdAt", c.createdAt)
            obj.put("totalOdds", c.totalOdds)
            obj.put("stake", c.stake)
            obj.put("status", c.status.name)
            obj.put("memo", c.memo)
            val legsArr = JSONArray()
            c.legs.forEach { l ->
                val lObj = JSONObject()
                lObj.put("matchId", l.matchId)
                lObj.put("matchTitle", l.matchTitle)
                lObj.put("league", l.league)
                lObj.put("kickoff", l.kickoff)
                lObj.put("pickId", l.pickId)
                lObj.put("pickLabel", l.pickLabel)
                lObj.put("odds", l.odds)
                lObj.put("style", l.style.name)
                lObj.put("note", l.note)
                lObj.put("risk", l.risk)
                legsArr.put(lObj)
            }
            obj.put("legs", legsArr)
            arr.put(obj)
        }
        prefs.edit().putString(KEY_SAVED_COMBOS, arr.toString()).apply()
    }

    fun loadFeedUrl(): String = prefs.getString(KEY_FEED_URL, "") ?: ""
    fun saveFeedUrl(url: String) {
        prefs.edit().putString(KEY_FEED_URL, url.trim()).apply()
    }

    fun loadLastSyncAt(): String = prefs.getString(KEY_LAST_SYNC_AT, "기본 내장 샘플") ?: "기본 내장 샘플"
    fun loadLastSyncSource(): String = prefs.getString(KEY_LAST_SYNC_SOURCE, "sample-seed") ?: "sample-seed"

    fun saveSyncMeta(updatedAt: String, source: String) {
        prefs.edit()
            .putString(KEY_LAST_SYNC_AT, updatedAt)
            .putString(KEY_LAST_SYNC_SOURCE, source)
            .apply()
    }

    fun loadDarkMode(): Boolean = prefs.getBoolean(KEY_DARK_MODE, true)
    fun saveDarkMode(enabled: Boolean) {
        prefs.edit().putBoolean(KEY_DARK_MODE, enabled).apply()
    }

    companion object {
        private const val KEY_MATCHES = "matches_json_v2"
        private const val KEY_SAVED_COMBOS = "saved_combos_json"
        private const val KEY_DARK_MODE = "dark_mode"
        private const val KEY_FEED_URL = "remote_feed_url"
        private const val KEY_LAST_SYNC_AT = "last_sync_at"
        private const val KEY_LAST_SYNC_SOURCE = "last_sync_source"

        fun parseMatchesArray(arr: JSONArray): List<MatchItem> {
            val list = mutableListOf<MatchItem>()
            for (i in 0 until arr.length()) {
                val obj = arr.getJSONObject(i)
                val picksArr = obj.optJSONArray("picks") ?: JSONArray()
                val picks = mutableListOf<PickOption>()
                for (j in 0 until picksArr.length()) {
                    val p = picksArr.getJSONObject(j)
                    picks.add(
                        PickOption(
                            id = p.getString("id"),
                            label = p.getString("label"),
                            odds = p.getDouble("odds"),
                            style = runCatching { PickStyle.valueOf(p.getString("style")) }.getOrDefault(PickStyle.BALANCED),
                            note = p.optString("note", ""),
                            risk = p.optString("risk", "")
                        )
                    )
                }
                list.add(
                    MatchItem(
                        id = obj.getString("id"),
                        league = obj.getString("league"),
                        kickoff = obj.getString("kickoff"),
                        dateLabel = obj.optString("dateLabel", "예정 경기"),
                        homeTeam = obj.getString("homeTeam"),
                        awayTeam = obj.getString("awayTeam"),
                        summary = obj.optString("summary", ""),
                        picks = picks
                    )
                )
            }
            return list
        }
    }
}
