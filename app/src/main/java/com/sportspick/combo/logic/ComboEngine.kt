package com.sportspick.combo.logic

import com.sportspick.combo.model.GeneratedCombo
import com.sportspick.combo.model.MatchItem
import com.sportspick.combo.model.PickOption
import com.sportspick.combo.model.PickStyle
import com.sportspick.combo.model.SlipLeg
import com.sportspick.combo.model.StyleFilter
import kotlin.math.abs

object ComboEngine {

    fun calculateTotalOdds(legs: List<SlipLeg>): Double {
        if (legs.isEmpty()) return 0.0
        return legs.fold(1.0) { acc, leg -> acc * leg.odds }
    }

    private fun normalizeTeamKey(raw: String): String {
        val stopWords = setOf(
            "fc", "cf", "sc", "ac", "afc", "rc", "cd", "ud", "as", "ss", "ssc",
            "vfb", "vfl", "tsg", "rb", "sv", "bv", "fk", "sk", "bc", "de", "la",
            "club", "clube", "sporting", "real", "atletico", "atlético", "united", "city"
        )
        return raw.lowercase()
            .replace(Regex("[^a-z0-9가-힣\\s]"), " ")
            .split(Regex("\\s+"))

            .filter { it.isNotBlank() && it !in stopWords }
            .joinToString(" ")
            .ifBlank { raw.lowercase().trim() }
    }

    private fun matchTeamKey(match: MatchItem): String =
        "${normalizeTeamKey(match.homeTeam)}|${normalizeTeamKey(match.awayTeam)}"

    private fun hasRealOdds(pick: PickOption): Boolean =
        !pick.note.contains("실배당 확인 필요") && !pick.note.contains("공개 일정 기본값")

    fun generate(
        matches: List<MatchItem>,
        minOdds: Double,
        folderCount: Int?, // null = auto (2..4)
        styleFilter: StyleFilter,
        maxResults: Int = 10
    ): List<GeneratedCombo> {
        val targetStyle = styleFilter.style

        // 1) 유효한 경기/픽 필터링 + 동일 매치업 사전 중복 제거 (실배당 우선)
        val seenInitialKeys = mutableSetOf<String>()
        val eligibleAll = matches
            .mapNotNull { m ->
                if (m.homeTeam.isBlank() || m.awayTeam.isBlank()) return@mapNotNull null
                val validPicks = m.picks.filter { p ->
                    p.label.isNotBlank() && p.odds.isFinite() && p.odds > 1.0
                }
                if (validPicks.isEmpty()) null else m.copy(picks = validPicks)
            }
            .sortedWith(
                compareByDescending<MatchItem> { m -> if (m.picks.any(::hasRealOdds)) 1 else 0 }
                    .thenByDescending { m ->
                        if (targetStyle == null) 0 else m.picks.count { it.style == targetStyle }
                    }
            )
            .filter { m ->
                val tKey = matchTeamKey(m)
                seenInitialKeys.add(m.id) && seenInitialKeys.add(tKey)
            }

        if (eligibleAll.size < 2) return emptyList()

        // 2) 전역 중복 방지 세트 (match.id + 정규화된 home|away)
        val globalUsedMatchKeys = mutableSetOf<String>()
        val results = mutableListOf<GeneratedCombo>()

        // 조합을 1개씩 탐욕적으로 확정하고, 사용된 경기는 전역에서 영구 제외 (양방금지 & 재사용 금지)
        while (results.size < maxResults) {
            val remaining = eligibleAll.filter { m ->
                m.id !in globalUsedMatchKeys && matchTeamKey(m) !in globalUsedMatchKeys
            }
            if (remaining.size < 2) break

            val allowedSizes = if (folderCount != null) {
                if (folderCount > remaining.size) break
                listOf(folderCount.coerceAtLeast(2))
            } else {
                (2..minOf(4, remaining.size)).toList()
            }

            // 탐색 속도 보호를 위해 상위 16경기 풀에서 최적 1조합 탐색
            val pool = remaining.take(16)
            var bestCombo: GeneratedCombo? = null
            var bestScore: Triple<Int, Double, Int>? = null // (-styleMatches, |odds-minOdds|, size)
            var visited = 0
            val maxVisited = 12_000

            fun dfs(
                startIdx: Int,
                targetSize: Int,
                current: MutableList<SlipLeg>,
                currentOdds: Double
            ) {
                if (visited > maxVisited) return
                visited++

                if (current.size == targetSize) {
                    if (currentOdds >= minOdds - 1e-9) {
                        val styleCount = if (targetStyle != null) {
                            current.count { it.style == targetStyle }
                        } else 0
                        if (targetStyle != null && styleCount == 0) return

                        val score = Triple(
                            -styleCount,
                            abs(currentOdds - minOdds),
                            current.size
                        )
                        if (bestScore == null ||
                            score.first < bestScore!!.first ||
                            (score.first == bestScore!!.first && score.second < bestScore!!.second - 1e-6) ||
                            (score.first == bestScore!!.first && abs(score.second - bestScore!!.second) <= 1e-6 && score.third < bestScore!!.third)
                        ) {
                            bestScore = score
                            val primaryStyle = resolvePrimaryStyle(current)
                            val riskLevel = when {
                                currentOdds < 4.5 && current.size <= 3 -> "중간 이하"
                                currentOdds < 7.0 -> "중간"
                                else -> "높음"
                            }
                            val key = current.map { it.pickId }.sorted().joinToString("|")
                            bestCombo = GeneratedCombo(
                                id = key,
                                legs = current.toList(),
                                totalOdds = currentOdds,
                                primaryStyle = primaryStyle,
                                riskLevel = riskLevel,
                                analysisSummary = buildSummary(current, primaryStyle, currentOdds)
                            )
                        }
                    }
                    return
                }

                val remainingNeeded = targetSize - current.size
                for (i in startIdx..pool.size - remainingNeeded) {
                    if (visited > maxVisited) return
                    val match = pool[i]
                    // 경기당 대표 1픽만 우선 탐색 (실배당 > 스타일 일치 > 목표 근접)
                    val orderedPicks = match.picks.sortedWith(
                        compareByDescending<PickOption> { if (hasRealOdds(it)) 1 else 0 }
                            .thenByDescending { if (targetStyle != null && it.style == targetStyle) 1 else 0 }
                            .thenBy { abs(it.odds - 1.95) }
                    )
                    for (pick in orderedPicks.take(3)) {
                        val leg = SlipLeg(
                            matchId = match.id,
                            matchTitle = match.title,
                            league = match.league,
                            kickoff = match.kickoff,
                            pickId = pick.id,
                            pickLabel = pick.label,
                            odds = pick.odds,
                            style = pick.style,
                            note = pick.note,
                            risk = pick.risk
                        )
                        current.add(leg)
                        dfs(i + 1, targetSize, current, currentOdds * pick.odds)
                        current.removeAt(current.lastIndex)
                    }
                }
            }

            allowedSizes.forEach { size ->
                if (size <= pool.size) {
                    dfs(0, size, mutableListOf(), 1.0)
                }
            }

            val chosen = bestCombo ?: break
            results.add(chosen)
            // 확정된 조합의 모든 경기를 전역 중복 방지 세트에 영구 등록
            chosen.legs.forEach { leg ->
                globalUsedMatchKeys.add(leg.matchId)
                val origin = eligibleAll.firstOrNull { it.id == leg.matchId }
                if (origin != null) {
                    globalUsedMatchKeys.add(matchTeamKey(origin))
                }
            }
        }

        return results
    }

    private fun resolvePrimaryStyle(legs: List<SlipLeg>): PickStyle {
        val grouped = legs.groupingBy { it.style }.eachCount()
        return grouped.maxByOrNull { it.value }?.key ?: PickStyle.BALANCED
    }

    private fun buildSummary(
        legs: List<SlipLeg>,
        primaryStyle: PickStyle,
        totalOdds: Double
    ): String {
        val oddsText = String.format("%.2f", totalOdds)
        return when (primaryStyle) {
            PickStyle.BALANCED -> "${legs.size}폴더 합산 ${oddsText}배 · 중복 경기 없음 · 안정 밸런스 조합"
            PickStyle.GOALS -> "${legs.size}폴더 합산 ${oddsText}배 · 중복 경기 없음 · 득점 흐름 조합"
            PickStyle.HIGH_VALUE -> "${legs.size}폴더 합산 ${oddsText}배 · 중복 경기 없음 · 고배당 가치 조합"
        }
    }
}
