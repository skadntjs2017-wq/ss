package com.sportspick.combo.model

enum class PickStyle(val label: String) {
    BALANCED("안정 밸런스"),
    GOALS("득점 흐름"),
    HIGH_VALUE("고배당 가치")
}

enum class ComboStatus(val label: String) {
    PENDING("대기"),
    HIT("적중"),
    MISS("미적중")
}

enum class FolderOption(val label: String, val count: Int?) {
    AUTO("자동", null),
    TWO("2폴더", 2),
    THREE("3폴더", 3),
    FOUR("4폴더", 4)
}

enum class StyleFilter(val label: String, val style: PickStyle?) {
    ALL("전체 스타일", null),
    BALANCED("안정 밸런스", PickStyle.BALANCED),
    GOALS("득점 흐름", PickStyle.GOALS),
    HIGH_VALUE("고배당 가치", PickStyle.HIGH_VALUE)
}

data class PickOption(
    val id: String,
    val label: String,
    val odds: Double,
    val style: PickStyle,
    val note: String = "",
    val risk: String = ""
)

data class MatchItem(
    val id: String,
    val league: String,
    val kickoff: String,
    val dateLabel: String = "12/22(화) 새벽",
    val homeTeam: String,
    val awayTeam: String,
    val summary: String = "",
    val picks: List<PickOption>
) {
    val title: String get() = "$homeTeam vs $awayTeam"
}

data class SlipLeg(
    val matchId: String,
    val matchTitle: String,
    val league: String,
    val kickoff: String,
    val pickId: String,
    val pickLabel: String,
    val odds: Double,
    val style: PickStyle,
    val note: String = "",
    val risk: String = ""
)

data class GeneratedCombo(
    val id: String,
    val legs: List<SlipLeg>,
    val totalOdds: Double,
    val primaryStyle: PickStyle,
    val riskLevel: String,
    val analysisSummary: String
)

data class SavedCombo(
    val id: String,
    val title: String,
    val createdAt: String,
    val legs: List<SlipLeg>,
    val totalOdds: Double,
    val stake: Long,
    val status: ComboStatus,
    val memo: String = ""
) {
    val expectedPayout: Long get() = (stake * totalOdds).toLong()
    val actualProfit: Long
        get() = when (status) {
            ComboStatus.HIT -> expectedPayout - stake
            ComboStatus.MISS -> -stake
            ComboStatus.PENDING -> 0L
        }
}
