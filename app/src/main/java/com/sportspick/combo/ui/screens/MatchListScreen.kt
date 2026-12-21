package com.sportspick.combo.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.CloudDownload
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.sportspick.combo.model.MatchItem
import com.sportspick.combo.model.PickOption
import com.sportspick.combo.model.PickStyle
import com.sportspick.combo.model.SlipLeg
import com.sportspick.combo.ui.components.DisclaimerBanner
import com.sportspick.combo.ui.components.StyleBadge
import com.sportspick.combo.ui.components.formatOdds
import java.util.UUID

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun MatchListScreen(
    matches: List<MatchItem>,
    slipLegs: List<SlipLeg>,
    feedUrl: String,
    lastSyncAt: String,
    lastSyncSource: String,
    isSyncing: Boolean,
    onSyncFeed: (String) -> Unit,
    onTogglePick: (MatchItem, PickOption) -> Unit,
    onAddOrUpdateMatch: (MatchItem) -> Unit,
    onDeleteMatch: (String) -> Unit,
    onAddPickToMatch: (String, PickOption) -> Unit,
    onDeletePickFromMatch: (String, String) -> Unit
) {
    val leagues = remember(matches) { listOf("전체") + matches.map { it.league }.distinct() }
    var selectedLeague by remember { mutableStateOf("전체") }
    var searchQuery by remember { mutableStateOf("") }
    var showFeedPanel by remember { mutableStateOf(false) }
    var urlInput by remember(feedUrl) { mutableStateOf(feedUrl) }

    var showMatchDialog by remember { mutableStateOf(false) }
    var editingMatch by remember { mutableStateOf<MatchItem?>(null) }
    var pickDialogMatchId by remember { mutableStateOf<String?>(null) }

    val filtered = remember(matches, selectedLeague, searchQuery) {
        val q = searchQuery.trim().lowercase()
        matches.filter { m ->
            val leagueOk = selectedLeague == "전체" || m.league == selectedLeague
            val queryOk = q.isEmpty() ||
                m.title.lowercase().contains(q) ||
                m.league.lowercase().contains(q) ||
                m.summary.lowercase().contains(q)
            leagueOk && queryOk
        }
    }

    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item {
            Spacer(modifier = Modifier.height(6.dp))
            DisclaimerBanner()
        }

        // Free Server Feed Sync Card
        item {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(14.dp),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.primary.copy(alpha = 0.35f))
            ) {
                Column(
                    modifier = Modifier.padding(12.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Row(
                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(
                                Icons.Default.CloudDownload,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.primary,
                                modifier = Modifier.size(18.dp)
                            )
                            Column {
                                Text("무료 서버 피드 동기화", fontSize = 13.sp, fontWeight = FontWeight.Bold)
                                Text(
                                    "최근: $lastSyncAt · ${matches.size}경기 ($lastSyncSource)",
                                    fontSize = 11.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                        TextButton(onClick = { showFeedPanel = !showFeedPanel }) {
                            Text(if (showFeedPanel) "접기" else "URL 설정", fontSize = 11.sp)
                        }
                    }

                    if (showFeedPanel) {
                        OutlinedTextField(
                            value = urlInput,
                            onValueChange = { urlInput = it },
                            label = { Text("GitHub Raw / Pages matches.json URL") },
                            placeholder = { Text("https://raw.githubusercontent.com/.../data/matches.json") },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth()
                        )
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Button(
                                onClick = { onSyncFeed(urlInput) },
                                enabled = !isSyncing,
                                modifier = Modifier.weight(1f),
                                shape = RoundedCornerShape(9.dp)
                            ) {
                                if (isSyncing) {
                                    CircularProgressIndicator(
                                        modifier = Modifier.size(16.dp),
                                        strokeWidth = 2.dp,
                                        color = MaterialTheme.colorScheme.onPrimary
                                    )
                                } else {
                                    Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(16.dp))
                                }
                                Text(if (isSyncing) " 동기화 중..." else " 서버에서 새로고침", fontSize = 12.sp)
                            }
                        }
                    }
                }
            }
        }

        item {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column {
                    Text(
                        text = "경기 목록 (${filtered.size}경기)",
                        fontSize = 18.sp,
                        fontWeight = FontWeight.Bold
                    )
                    Text(
                        text = "픽을 탭하면 조합함에 자동 반영(경기당 1픽)",
                        fontSize = 12.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                Button(
                    onClick = {
                        editingMatch = null
                        showMatchDialog = true
                    },
                    shape = RoundedCornerShape(10.dp)
                ) {
                    Icon(Icons.Default.Add, contentDescription = null, modifier = Modifier.size(16.dp))
                    Text(" 경기 추가", fontSize = 12.sp)
                }
            }
        }

        item {
            OutlinedTextField(
                value = searchQuery,
                onValueChange = { searchQuery = it },
                leadingIcon = { Icon(Icons.Default.Search, contentDescription = null) },
                placeholder = { Text("팀명 또는 리그 검색 (예: 첼시, EPL)") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth()
            )
        }

        item {
            Row(
                modifier = Modifier.horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                leagues.forEach { league ->
                    FilterChip(
                        selected = selectedLeague == league,
                        onClick = { selectedLeague = league },
                        label = { Text(league, fontSize = 12.sp) }
                    )
                }
            }
        }

        items(filtered, key = { it.id }) { match ->
            val activePickId = slipLegs.firstOrNull { it.matchId == match.id }?.pickId
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(14.dp),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                border = BorderStroke(
                    width = if (activePickId != null) 1.5.dp else 1.dp,
                    color = if (activePickId != null) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline.copy(alpha = 0.4f)
                )
            ) {
                Column(modifier = Modifier.padding(14.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Row(
                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Surface(
                                color = MaterialTheme.colorScheme.primaryContainer,
                                shape = RoundedCornerShape(6.dp)
                            ) {
                                Text(
                                    text = match.league,
                                    color = MaterialTheme.colorScheme.onPrimaryContainer,
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.Bold,
                                    modifier = Modifier.padding(horizontal = 7.dp, vertical = 2.dp)
                                )
                            }
                            Text(
                                text = "${match.dateLabel} · ${match.kickoff}",
                                fontSize = 11.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                        Row {
                            IconButton(
                                onClick = {
                                    editingMatch = match
                                    showMatchDialog = true
                                },
                                modifier = Modifier.size(30.dp)
                            ) {
                                Icon(Icons.Default.Edit, contentDescription = "경기 편집", modifier = Modifier.size(16.dp))
                            }
                            IconButton(
                                onClick = { onDeleteMatch(match.id) },
                                modifier = Modifier.size(30.dp)
                            ) {
                                Icon(
                                    Icons.Default.Delete,
                                    contentDescription = "경기 삭제",
                                    tint = MaterialTheme.colorScheme.error,
                                    modifier = Modifier.size(16.dp)
                                )
                            }
                        }
                    }

                    Spacer(modifier = Modifier.height(6.dp))
                    Text(
                        text = match.title,
                        fontSize = 16.sp,
                        fontWeight = FontWeight.Bold
                    )
                    if (match.summary.isNotBlank()) {
                        Spacer(modifier = Modifier.height(3.dp))
                        Text(
                            text = match.summary,
                            fontSize = 12.sp,
                            lineHeight = 16.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }

                    Spacer(modifier = Modifier.height(10.dp))
                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        match.picks.forEach { pick ->
                            val isSelected = activePickId == pick.id
                            Surface(
                                onClick = { onTogglePick(match, pick) },
                                shape = RoundedCornerShape(10.dp),
                                color = if (isSelected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant,
                                border = BorderStroke(
                                    1.dp,
                                    if (isSelected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline.copy(alpha = 0.4f)
                                )
                            ) {
                                Row(
                                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 7.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(6.dp)
                                ) {
                                    if (isSelected) {
                                        Icon(
                                            Icons.Default.Check,
                                            contentDescription = null,
                                            tint = MaterialTheme.colorScheme.onPrimary,
                                            modifier = Modifier.size(14.dp)
                                        )
                                    }
                                    Text(
                                        text = pick.label,
                                        fontSize = 12.sp,
                                        fontWeight = FontWeight.SemiBold,
                                        color = if (isSelected) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurface
                                    )
                                    Text(
                                        text = formatOdds(pick.odds),
                                        fontSize = 12.sp,
                                        fontWeight = FontWeight.Bold,
                                        color = if (isSelected) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.primary
                                    )
                                }
                            }
                        }
                    }

                    Spacer(modifier = Modifier.height(8.dp))
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        val activePick = match.picks.firstOrNull { it.id == activePickId }
                        if (activePick != null) {
                            StyleBadge(activePick.style)
                        } else {
                            Text(
                                text = "옵션 ${match.picks.size}개",
                                fontSize = 11.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                        TextButton(onClick = { pickDialogMatchId = match.id }) {
                            Icon(Icons.Default.Add, contentDescription = null, modifier = Modifier.size(15.dp))
                            Text(" 픽 추가", fontSize = 12.sp)
                        }
                    }

                    val selectedPickObj = match.picks.firstOrNull { it.id == activePickId }
                    if (selectedPickObj != null && (selectedPickObj.note.isNotBlank() || selectedPickObj.risk.isNotBlank())) {
                        Surface(
                            modifier = Modifier.fillMaxWidth(),
                            color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.55f),
                            shape = RoundedCornerShape(8.dp)
                        ) {
                            Column(modifier = Modifier.padding(9.dp)) {
                                if (selectedPickObj.note.isNotBlank()) {
                                    Text("근거: ${selectedPickObj.note}", fontSize = 11.sp)
                                }
                                if (selectedPickObj.risk.isNotBlank()) {
                                    Text(
                                        "리스크: ${selectedPickObj.risk}",
                                        fontSize = 11.sp,
                                        color = MaterialTheme.colorScheme.error
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }

        item { Spacer(modifier = Modifier.height(24.dp)) }
    }

    if (showMatchDialog) {
        MatchEditDialog(
            initial = editingMatch,
            onDismiss = { showMatchDialog = false },
            onSave = { match ->
                onAddOrUpdateMatch(match)
                showMatchDialog = false
            }
        )
    }

    val targetMatch = matches.firstOrNull { it.id == pickDialogMatchId }
    if (targetMatch != null) {
        AddPickDialog(
            match = targetMatch,
            onDismiss = { pickDialogMatchId = null },
            onAdd = { pick ->
                onAddPickToMatch(targetMatch.id, pick)
                pickDialogMatchId = null
            },
            onDeletePick = { pickId ->
                onDeletePickFromMatch(targetMatch.id, pickId)
            }
        )
    }
}

@Composable
private fun MatchEditDialog(
    initial: MatchItem?,
    onDismiss: () -> Unit,
    onSave: (MatchItem) -> Unit
) {
    var league by remember { mutableStateOf(initial?.league ?: "EPL") }
    var dateLabel by remember { mutableStateOf(initial?.dateLabel ?: "2026-12-22 새벽") }
    var kickoff by remember { mutableStateOf(initial?.kickoff ?: "05:00") }
    var home by remember { mutableStateOf(initial?.homeTeam ?: "") }
    var away by remember { mutableStateOf(initial?.awayTeam ?: "") }
    var summary by remember { mutableStateOf(initial?.summary ?: "") }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(if (initial == null) "새 경기 추가" else "경기 정보 편집") },
        text = {
            Column(
                modifier = Modifier.verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                OutlinedTextField(value = league, onValueChange = { league = it }, label = { Text("리그") }, singleLine = true)
                OutlinedTextField(value = dateLabel, onValueChange = { dateLabel = it }, label = { Text("날짜 메모") }, singleLine = true)
                OutlinedTextField(value = kickoff, onValueChange = { kickoff = it }, label = { Text("킥오프 시간 (예: 05:00)") }, singleLine = true)
                OutlinedTextField(value = home, onValueChange = { home = it }, label = { Text("홈팀") }, singleLine = true)
                OutlinedTextField(value = away, onValueChange = { away = it }, label = { Text("원정팀") }, singleLine = true)
                OutlinedTextField(value = summary, onValueChange = { summary = it }, label = { Text("분석 요약 (선택)") }, maxLines = 3)
            }
        },
        confirmButton = {
            Button(
                onClick = {
                    val h = home.trim()
                    val a = away.trim()
                    if (h.isNotEmpty() && a.isNotEmpty()) {
                        onSave(
                            MatchItem(
                                id = initial?.id ?: "m-${UUID.randomUUID().toString().take(8)}",
                                league = league.trim().ifEmpty { "기타" },
                                kickoff = kickoff.trim().ifEmpty { "00:00" },
                                dateLabel = dateLabel.trim().ifEmpty { "오늘" },
                                homeTeam = h,
                                awayTeam = a,
                                summary = summary.trim(),
                                picks = initial?.picks ?: emptyList()
                            )
                        )
                    }
                }
            ) { Text("저장") }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text("취소") }
        }
    )
}

@Composable
private fun AddPickDialog(
    match: MatchItem,
    onDismiss: () -> Unit,
    onAdd: (PickOption) -> Unit,
    onDeletePick: (String) -> Unit
) {
    var label by remember { mutableStateOf("") }
    var oddsText by remember { mutableStateOf("1.85") }
    var style by remember { mutableStateOf(PickStyle.BALANCED) }
    var note by remember { mutableStateOf("") }
    var risk by remember { mutableStateOf("") }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("${match.title} 픽 관리") },
        text = {
            Column(
                modifier = Modifier.verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                if (match.picks.isNotEmpty()) {
                    Text("등록된 픽", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                    match.picks.forEach { p ->
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Text("${p.label} (${formatOdds(p.odds)})", fontSize = 12.sp)
                            IconButton(
                                onClick = { onDeletePick(p.id) },
                                modifier = Modifier.size(28.dp)
                            ) {
                                Icon(Icons.Default.Delete, contentDescription = "삭제", modifier = Modifier.size(16.dp))
                            }
                        }
                    }
                }
                Text("새 픽 추가", fontSize = 12.sp, fontWeight = FontWeight.Bold)
                OutlinedTextField(value = label, onValueChange = { label = it }, label = { Text("픽 이름 (예: 오버 2.5)") }, singleLine = true)
                OutlinedTextField(
                    value = oddsText,
                    onValueChange = { oddsText = it },
                    label = { Text("배당률 (예: 1.85)") },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                    singleLine = true
                )
                Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    PickStyle.entries.forEach { s ->
                        OutlinedButton(
                            onClick = { style = s },
                            border = BorderStroke(
                                if (style == s) 2.dp else 1.dp,
                                if (style == s) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline
                            )
                        ) {
                            Text(
                                text = when (s) {
                                    PickStyle.BALANCED -> "안정"
                                    PickStyle.GOALS -> "득점"
                                    PickStyle.HIGH_VALUE -> "고배당"
                                },
                                fontSize = 11.sp
                            )
                        }
                    }
                }
                OutlinedTextField(value = note, onValueChange = { note = it }, label = { Text("분석 근거 (선택)") })
                OutlinedTextField(value = risk, onValueChange = { risk = it }, label = { Text("리스크 메모 (선택)") })
            }
        },
        confirmButton = {
            Button(
                onClick = {
                    val odds = oddsText.toDoubleOrNull()
                    if (label.isNotBlank() && odds != null && odds > 1.0) {
                        onAdd(
                            PickOption(
                                id = "p-${UUID.randomUUID().toString().take(8)}",
                                label = label.trim(),
                                odds = odds,
                                style = style,
                                note = note.trim(),
                                risk = risk.trim()
                            )
                        )
                    }
                }
            ) { Text("추가") }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text("닫기") }
        }
    )
}
