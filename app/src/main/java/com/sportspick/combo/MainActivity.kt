package com.sportspick.combo

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.DarkMode
import androidx.compose.material.icons.filled.Inventory2
import androidx.compose.material.icons.filled.LightMode
import androidx.compose.material.icons.filled.ShoppingBag
import androidx.compose.material.icons.filled.SportsSoccer
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import com.sportspick.combo.data.ComboStorage
import com.sportspick.combo.data.RemoteFeedRepository
import com.sportspick.combo.model.ComboStatus
import com.sportspick.combo.model.SavedCombo
import com.sportspick.combo.model.SlipLeg
import com.sportspick.combo.ui.screens.AutoGeneratorScreen
import com.sportspick.combo.ui.screens.MatchListScreen
import com.sportspick.combo.ui.screens.SlipScreen
import com.sportspick.combo.ui.screens.VaultScreen
import com.sportspick.combo.ui.theme.SportsPickTheme
import kotlinx.coroutines.launch
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.UUID

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val storage = ComboStorage(applicationContext)
        setContent {
            SportsPickApp(storage)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SportsPickApp(storage: ComboStorage) {
    var darkTheme by remember { mutableStateOf(storage.loadDarkMode()) }
    var selectedTab by remember { mutableIntStateOf(0) }
    var matches by remember { mutableStateOf(storage.loadMatches()) }
    var savedCombos by remember { mutableStateOf(storage.loadSavedCombos()) }
    var slipLegs by remember { mutableStateOf<List<SlipLeg>>(emptyList()) }
    var feedUrl by remember { mutableStateOf(storage.loadFeedUrl()) }
    var lastSyncAt by remember { mutableStateOf(storage.loadLastSyncAt()) }
    var lastSyncSource by remember { mutableStateOf(storage.loadLastSyncSource()) }
    var isSyncing by remember { mutableStateOf(false) }
    var showInfoDialog by remember { mutableStateOf(false) }

    val snackbarHostState = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()

    fun notify(msg: String) {
        scope.launch { snackbarHostState.showSnackbar(msg) }
    }

    fun nowLabel(): String =
        SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.KOREA).format(Date())

    fun syncRemoteFeed(inputUrl: String) {
        val cleaned = inputUrl.trim()
        feedUrl = cleaned
        storage.saveFeedUrl(cleaned)
        if (cleaned.isEmpty()) {
            notify("GitHub Raw 또는 Pages의 matches.json URL을 입력해 주세요.")
            return
        }
        scope.launch {
            isSyncing = true
            val result = RemoteFeedRepository.fetchMatchesJson(cleaned)
            isSyncing = false
            result.onSuccess { payload ->
                matches = payload.matches
                lastSyncAt = payload.updatedAt
                lastSyncSource = payload.source
                storage.saveMatches(payload.matches)
                storage.saveSyncMeta(payload.updatedAt, payload.source)
                notify("무료 서버에서 ${payload.matches.size}경기를 불러왔습니다.")
            }.onFailure { err ->
                notify("동기화 실패(로컬 캐시 유지): ${err.message ?: "네트워크 오류"}")
            }
        }
    }

    SportsPickTheme(darkTheme = darkTheme) {
        Scaffold(
            snackbarHost = { SnackbarHost(snackbarHostState) },
            topBar = {
                TopAppBar(
                    title = {
                        Text(
                            text = "스포츠픽 조합기",
                            fontWeight = FontWeight.ExtraBold
                        )
                    },
                    actions = {
                        TextButton(onClick = { showInfoDialog = true }) {
                            Text("안내")
                        }
                        IconButton(
                            onClick = {
                                darkTheme = !darkTheme
                                storage.saveDarkMode(darkTheme)
                            }
                        ) {
                            Icon(
                                imageVector = if (darkTheme) Icons.Default.LightMode else Icons.Default.DarkMode,
                                contentDescription = "테마 전환"
                            )
                        }
                    }
                )
            },
            bottomBar = {
                NavigationBar {
                    NavigationBarItem(
                        selected = selectedTab == 0,
                        onClick = { selectedTab = 0 },
                        icon = { Icon(Icons.Default.SportsSoccer, contentDescription = null) },
                        label = { Text("경기목록") }
                    )
                    NavigationBarItem(
                        selected = selectedTab == 1,
                        onClick = { selectedTab = 1 },
                        icon = { Icon(Icons.Default.AutoAwesome, contentDescription = null) },
                        label = { Text("자동조합") }
                    )
                    NavigationBarItem(
                        selected = selectedTab == 2,
                        onClick = { selectedTab = 2 },
                        icon = {
                            BadgedBox(
                                badge = {
                                    if (slipLegs.isNotEmpty()) {
                                        Badge { Text(slipLegs.size.toString()) }
                                    }
                                }
                            ) {
                                Icon(Icons.Default.ShoppingBag, contentDescription = null)
                            }
                        },
                        label = { Text("조합함") }
                    )
                    NavigationBarItem(
                        selected = selectedTab == 3,
                        onClick = { selectedTab = 3 },
                        icon = { Icon(Icons.Default.Inventory2, contentDescription = null) },
                        label = { Text("보관함") }
                    )
                }
            }
        ) { innerPadding ->
            Box(modifier = Modifier.padding(innerPadding)) {
                when (selectedTab) {
                    0 -> MatchListScreen(
                        matches = matches,
                        slipLegs = slipLegs,
                        feedUrl = feedUrl,
                        lastSyncAt = lastSyncAt,
                        lastSyncSource = lastSyncSource,
                        isSyncing = isSyncing,
                        onSyncFeed = { syncRemoteFeed(it) },
                        onTogglePick = { match, pick ->
                            val existing = slipLegs.firstOrNull { it.matchId == match.id }
                            slipLegs = if (existing?.pickId == pick.id) {
                                slipLegs.filterNot { it.matchId == match.id }
                            } else {
                                slipLegs.filterNot { it.matchId == match.id } + SlipLeg(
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
                            }
                            if (existing != null && existing.pickId != pick.id) {
                                notify("동일 경기 픽을 '${pick.label}'(으)로 교체했습니다.")
                            }
                        },
                        onAddOrUpdateMatch = { item ->
                            val exists = matches.any { it.id == item.id }
                            matches = if (exists) {
                                matches.map { if (it.id == item.id) item else it }
                            } else {
                                listOf(item) + matches
                            }
                            storage.saveMatches(matches)
                            notify(if (exists) "경기 정보를 수정했습니다." else "새 경기를 추가했습니다.")
                        },
                        onDeleteMatch = { id ->
                            matches = matches.filterNot { it.id == id }
                            slipLegs = slipLegs.filterNot { it.matchId == id }
                            storage.saveMatches(matches)
                            notify("경기를 삭제했습니다.")
                        },
                        onAddPickToMatch = { matchId, pick ->
                            matches = matches.map { m ->
                                if (m.id == matchId) m.copy(picks = m.picks + pick) else m
                            }
                            storage.saveMatches(matches)
                            notify("픽을 추가했습니다.")
                        },
                        onDeletePickFromMatch = { matchId, pickId ->
                            matches = matches.map { m ->
                                if (m.id == matchId) m.copy(picks = m.picks.filterNot { it.id == pickId }) else m
                            }
                            slipLegs = slipLegs.filterNot { it.pickId == pickId }
                            storage.saveMatches(matches)
                        }
                    )

                    1 -> AutoGeneratorScreen(
                        matches = matches,
                        onLoadToSlip = { combo ->
                            slipLegs = combo.legs
                            selectedTab = 2
                            notify("${combo.legs.size}폴더 추천 조합을 조합함에 담았습니다.")
                        },
                        onSaveToVault = { combo ->
                            val saved = SavedCombo(
                                id = "c-${UUID.randomUUID().toString().take(8)}",
                                title = "${combo.legs.size}폴더 ${combo.primaryStyle.label} (${String.format("%.2f", combo.totalOdds)}배)",
                                createdAt = nowLabel(),
                                legs = combo.legs,
                                totalOdds = combo.totalOdds,
                                stake = 10000L,
                                status = ComboStatus.PENDING,
                                memo = combo.analysisSummary
                            )
                            savedCombos = listOf(saved) + savedCombos
                            storage.saveSavedCombos(savedCombos)
                            notify("보관함에 저장했습니다.")
                        }
                    )

                    2 -> SlipScreen(
                        legs = slipLegs,
                        onRemoveLeg = { matchId ->
                            slipLegs = slipLegs.filterNot { it.matchId == matchId }
                        },
                        onClearSlip = {
                            slipLegs = emptyList()
                            notify("조합함을 비웠습니다.")
                        },
                        onSaveSlip = { title, stake, memo ->
                            val totalOdds = slipLegs.fold(1.0) { acc, l -> acc * l.odds }
                            val saved = SavedCombo(
                                id = "c-${UUID.randomUUID().toString().take(8)}",
                                title = title,
                                createdAt = nowLabel(),
                                legs = slipLegs,
                                totalOdds = totalOdds,
                                stake = stake,
                                status = ComboStatus.PENDING,
                                memo = memo
                            )
                            savedCombos = listOf(saved) + savedCombos
                            storage.saveSavedCombos(savedCombos)
                            slipLegs = emptyList()
                            selectedTab = 3
                            notify("조합 보관함에 저장했습니다.")
                        }
                    )

                    3 -> VaultScreen(
                        combos = savedCombos,
                        onUpdateStatus = { id, status ->
                            savedCombos = savedCombos.map { if (it.id == id) it.copy(status = status) else it }
                            storage.saveSavedCombos(savedCombos)
                        },
                        onDeleteCombo = { id ->
                            savedCombos = savedCombos.filterNot { it.id == id }
                            storage.saveSavedCombos(savedCombos)
                            notify("보관함 항목을 삭제했습니다.")
                        }
                    )
                }
            }
        }

        if (showInfoDialog) {
            AlertDialog(
                onDismissRequest = { showInfoDialog = false },
                title = { Text("참고용 분석 도구 안내") },
                text = {
                    Text(
                        "스포츠픽 조합기는 개인 경기 메모 정리, 무료 서버(GitHub Actions) JSON 피드 동기화, 동일 경기 중복 방지 자동 조합 탐색, 배당 곱셈 및 ROI 기록을 돕는 참고용 도구입니다. 실제 적중률이나 수익을 보장하지 않습니다."
                    )
                },
                confirmButton = {
                    TextButton(onClick = { showInfoDialog = false }) { Text("확인") }
                }
            )
        }
    }
}
