package com.sportspick.combo.logic

import com.sportspick.combo.model.GeneratedCombo
import com.sportspick.combo.model.MatchItem
import com.sportspick.combo.model.PickStyle
import com.sportspick.combo.model.SlipLeg
import com.sportspick.combo.model.StyleFilter
import kotlin.math.abs

object ComboEngine {

    fun calculateTotalOdds(legs: List<SlipLeg>): Double {
        if (legs.isEmpty()) return 0.0
        return legs.fold(1.0) { acc, leg -> acc * leg.odds }
    }

    fun generate(
        matches: List<MatchItem>,
        minOdds: Double,
        folderCount: Int?, // null = auto (2..4)
        styleFilter: StyleFilter,
        maxResults: Int = 10
    ): List<GeneratedCombo> {
        val targetStyle = styleFilter.style
        // Cap working match pool to keep combinatorial search instant on 15-30+ matches
        val eligibleMatches = matches
            .mapNotNull { m ->
                if (m.homeTeam.isBlank() || m.awayTeam.isBlank()) return@mapNotNull null
                val validPicks = m.picks.filter { p ->
                    p.label.isNotBlank() && p.odds.isFinite() && p.odds > 1.0
                }
                if (validPicks.isEmpty()) null else m.copy(picks = validPicks)
            }
            .sortedByDescending { m ->
                if (targetStyle == null) 0 else m.picks.count { it.style == targetStyle }
            }
            .take(12)

        if (eligibleMatches.size < 2) return emptyList()

        val allowedSizes = if (folderCount != null) {
            listOf(folderCount.coerceIn(2, eligibleMatches.size))
        } else {
            (2..minOf(4, eligibleMatches.size)).toList()
        }

        val candidates = mutableListOf<GeneratedCombo>()
        val seenKeys = mutableSetOf<String>()
        var visited = 0
        val maxVisited = 22_000

        fun dfs(
            startIdx: Int,
            targetSize: Int,
            current: MutableList<SlipLeg>,
            currentOdds: Double
        ) {
            if (visited > maxVisited || candidates.size >= 300) return
            visited++

            if (current.size == targetSize) {
                if (currentOdds >= minOdds - 1e-9) {
                    val styleCount = if (targetStyle != null) {
                        current.count { it.style == targetStyle }
                    } else 0
                    if (targetStyle != null && styleCount == 0) return

                    val key = current.map { it.pickId }.sorted().joinToString("|")
                    if (!seenKeys.add(key)) return

                    val primaryStyle = resolvePrimaryStyle(current)
                    val riskLevel = when {
                        currentOdds < 4.5 && current.size <= 3 -> "중간 이하"
                        currentOdds < 7.0 -> "중간"
                        else -> "높음"
                    }
                    candidates.add(
                        GeneratedCombo(
                            id = key,
                            legs = current.toList(),
                            totalOdds = currentOdds,
                            primaryStyle = primaryStyle,
                            riskLevel = riskLevel,
                            analysisSummary = buildSummary(current, primaryStyle, currentOdds)
                        )
                    )
                }
                return
            }

            val remainingNeeded = targetSize - current.size
            for (i in startIdx..eligibleMatches.size - remainingNeeded) {
                if (visited > maxVisited || candidates.size >= 300) return
                val match = eligibleMatches[i]
                // Prioritize style-matching picks first for better diversity
                val picksOrdered = if (targetStyle == null) {
                    match.picks
                } else {
                    match.picks.sortedByDescending { if (it.style == targetStyle) 1 else 0 }
                }
                for (pick in picksOrdered.take(4)) {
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
            dfs(0, size, mutableListOf(), 1.0)
        }

        val sorted = candidates.sortedWith(
            compareByDescending<GeneratedCombo> { combo ->
                if (targetStyle == null) 0
                else combo.legs.count { it.style == targetStyle }
            }
                .thenBy { abs(it.totalOdds - minOdds) }
                .thenBy { it.legs.size }
        )

        // Diversity pass: limit how often any single pick dominates the top results
        val picked = mutableListOf<GeneratedCombo>()
        val pickUsage = mutableMapOf<String, Int>()
        for (combo in sorted) {
            if (picked.size >= maxResults) break
            val maxUsed = combo.legs.maxOfOrNull { pickUsage.getOrDefault(it.pickId, 0) } ?: 0
            if (maxUsed < 4) {
                picked.add(combo)
                combo.legs.forEach { pickUsage[it.pickId] = pickUsage.getOrDefault(it.pickId, 0) + 1 }
            }
        }
        return if (picked.size < minOf(maxResults, sorted.size)) {
            (picked + sorted.filter { it !in picked }).take(maxResults)
        } else {
            picked
        }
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
            PickStyle.BALANCED -> "${legs.size}폴더 합산 ${oddsText}배 · 안정 축을 중심으로 리스크를 분산한 밸런스 조합"
            PickStyle.GOALS -> "${legs.size}폴더 합산 ${oddsText}배 · 득점 기대치와 양팀 공방 흐름을 겨냥한 득점 조합"
            PickStyle.HIGH_VALUE -> "${legs.size}폴더 합산 ${oddsText}배 · 이변 및 고배당 포인트를 포함한 공격적 가치 조합"
        }
    }
}
