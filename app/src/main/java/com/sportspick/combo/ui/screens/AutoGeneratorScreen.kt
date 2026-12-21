package com.sportspick.combo.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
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
import com.sportspick.combo.logic.ComboEngine
import com.sportspick.combo.model.FolderOption
import com.sportspick.combo.model.GeneratedCombo
import com.sportspick.combo.model.MatchItem
import com.sportspick.combo.model.StyleFilter
import com.sportspick.combo.ui.components.StyleBadge
import com.sportspick.combo.ui.components.formatOdds

@Composable
fun AutoGeneratorScreen(
    matches: List<MatchItem>,
    onLoadToSlip: (GeneratedCombo) -> Unit,
    onSaveToVault: (GeneratedCombo) -> Unit
) {
    var targetOddsText by remember { mutableStateOf("4.0") }
    var selectedFolder by remember { mutableStateOf(FolderOption.AUTO) }
    var selectedStyle by remember { mutableStateOf(StyleFilter.ALL) }
    var results by remember { mutableStateOf<List<GeneratedCombo>>(emptyList()) }

    fun runGenerate() {
        val minOdds = targetOddsText.toDoubleOrNull()?.coerceAtLeast(1.1) ?: 4.0
        results = ComboEngine.generate(
            matches = matches,
            minOdds = minOdds,
            folderCount = selectedFolder.count,
            styleFilter = selectedStyle
        )
    }

    LaunchedEffect(matches) {
        runGenerate()
    }

    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item {
            Spacer(modifier = Modifier.height(6.dp))
            Card(
                shape = RoundedCornerShape(14.dp),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
            ) {
                Column(
                    modifier = Modifier.padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Text("목표 배당 자동 조합 생성기", fontSize = 16.sp, fontWeight = FontWeight.Bold)

                    Text("최소 목표 배당", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                    Row(
                        modifier = Modifier.horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        listOf("3.0", "4.0", "5.0", "6.0", "8.0").forEach { preset ->
                            FilterChip(
                                selected = targetOddsText == preset,
                                onClick = {
                                    targetOddsText = preset
                                    runGenerate()
                                },
                                label = { Text("${preset}배+", fontSize = 12.sp) }
                            )
                        }
                    }

                    OutlinedTextField(
                        value = targetOddsText,
                        onValueChange = { targetOddsText = it },
                        label = { Text("직접 입력 (예: 4.2)") },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )

                    Text("폴더 수", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                    Row(
                        modifier = Modifier.horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        FolderOption.entries.forEach { opt ->
                            FilterChip(
                                selected = selectedFolder == opt,
                                onClick = {
                                    selectedFolder = opt
                                    runGenerate()
                                },
                                label = { Text(opt.label, fontSize = 12.sp) }
                            )
                        }
                    }

                    Text("스타일 필터", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                    Row(
                        modifier = Modifier.horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        StyleFilter.entries.forEach { filter ->
                            FilterChip(
                                selected = selectedStyle == filter,
                                onClick = {
                                    selectedStyle = filter
                                    runGenerate()
                                },
                                label = { Text(filter.label, fontSize = 12.sp) }
                            )
                        }
                    }

                    Button(
                        onClick = { runGenerate() },
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(10.dp)
                    ) {
                        Text("조합 생성하기 (동일 경기 중복 방지)", fontWeight = FontWeight.Bold)
                    }
                }
            }
        }

        item {
            Text(
                text = "추천 조합 결과 ${results.size}건",
                fontSize = 14.sp,
                fontWeight = FontWeight.Bold,
                modifier = Modifier.padding(top = 4.dp)
            )
        }

        if (results.isEmpty()) {
            item {
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
                ) {
                    Text(
                        text = "조건을 만족하는 조합이 없습니다. 목표 배당을 낮추거나 폴더 수를 '자동'으로 변경해 보세요.",
                        fontSize = 13.sp,
                        modifier = Modifier.padding(16.dp),
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }

        items(results, key = { it.id }) { combo ->
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(14.dp),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.4f))
            ) {
                Column(
                    modifier = Modifier.padding(14.dp),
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
                            StyleBadge(combo.primaryStyle)
                            Text(
                                text = "${combo.legs.size}폴더 · 리스크 ${combo.riskLevel}",
                                fontSize = 11.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                        Text(
                            text = "${formatOdds(combo.totalOdds)}배",
                            fontSize = 20.sp,
                            fontWeight = FontWeight.ExtraBold,
                            color = MaterialTheme.colorScheme.primary
                        )
                    }

                    Text(
                        text = combo.analysisSummary,
                        fontSize = 12.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )

                    combo.legs.forEach { leg ->
                        Surface(
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(8.dp),
                            color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.55f)
                        ) {
                            Column(modifier = Modifier.padding(9.dp)) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween
                                ) {
                                    Text(
                                        text = "[${leg.league}] ${leg.matchTitle}",
                                        fontSize = 12.sp,
                                        fontWeight = FontWeight.SemiBold
                                    )
                                    Text(
                                        text = "${leg.pickLabel} ${formatOdds(leg.odds)}",
                                        fontSize = 12.sp,
                                        fontWeight = FontWeight.Bold,
                                        color = MaterialTheme.colorScheme.primary
                                    )
                                }
                                if (leg.note.isNotBlank()) {
                                    Text("근거: ${leg.note}", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                }
                                if (leg.risk.isNotBlank()) {
                                    Text("리스크: ${leg.risk}", fontSize = 11.sp, color = MaterialTheme.colorScheme.error)
                                }
                            }
                        }
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        OutlinedButton(
                            onClick = { onLoadToSlip(combo) },
                            modifier = Modifier.weight(1f),
                            shape = RoundedCornerShape(9.dp)
                        ) {
                            Text("조합함에 담기", fontSize = 12.sp)
                        }
                        Button(
                            onClick = { onSaveToVault(combo) },
                            modifier = Modifier.weight(1f),
                            shape = RoundedCornerShape(9.dp)
                        ) {
                            Text("보관함 저장", fontSize = 12.sp)
                        }
                    }
                }
            }
        }

        item { Spacer(modifier = Modifier.height(24.dp)) }
    }
}
