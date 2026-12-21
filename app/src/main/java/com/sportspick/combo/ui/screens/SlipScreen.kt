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
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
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
import com.sportspick.combo.logic.ComboEngine
import com.sportspick.combo.model.SlipLeg
import com.sportspick.combo.ui.components.StyleBadge
import com.sportspick.combo.ui.components.formatOdds
import com.sportspick.combo.ui.components.formatWon

@Composable
fun SlipScreen(
    legs: List<SlipLeg>,
    onRemoveLeg: (String) -> Unit,
    onClearSlip: () -> Unit,
    onSaveSlip: (title: String, stake: Long, memo: String) -> Unit
) {
    var stakeText by remember { mutableStateOf("10000") }
    var titleText by remember { mutableStateOf("") }
    var memoText by remember { mutableStateOf("") }

    val totalOdds = ComboEngine.calculateTotalOdds(legs)
    val stake = stakeText.filter { it.isDigit() }.toLongOrNull() ?: 0L
    val expectedPayout = if (legs.isNotEmpty()) (stake * totalOdds).toLong() else 0L
    val expectedProfit = (expectedPayout - stake).coerceAtLeast(0L)

    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .padding(horizontal = 16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item {
            Spacer(modifier = Modifier.height(6.dp))
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text("수동 조합함 (${legs.size}폴더)", fontSize = 18.sp, fontWeight = FontWeight.Bold)
                if (legs.isNotEmpty()) {
                    OutlinedButton(onClick = onClearSlip, shape = RoundedCornerShape(9.dp)) {
                        Text("전체 비우기", fontSize = 12.sp)
                    }
                }
            }
        }

        if (legs.isEmpty()) {
            item {
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(14.dp),
                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
                ) {
                    Text(
                        text = "담긴 픽이 없습니다.\n'경기목록'에서 픽을 탭하거나 '자동조합'에서 추천 조합을 담아 보세요.",
                        fontSize = 13.sp,
                        lineHeight = 20.sp,
                        modifier = Modifier.padding(20.dp),
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        } else {
            items(legs, key = { it.matchId }) { leg ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp),
                    colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.4f))
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(12.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text("[${leg.league} · ${leg.kickoff}] ${leg.matchTitle}", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                            Spacer(modifier = Modifier.height(4.dp))
                            Row(
                                horizontalArrangement = Arrangement.spacedBy(8.dp),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text(
                                    text = "${leg.pickLabel} (${formatOdds(leg.odds)})",
                                    fontSize = 14.sp,
                                    fontWeight = FontWeight.Bold,
                                    color = MaterialTheme.colorScheme.primary
                                )
                                StyleBadge(leg.style)
                            }
                        }
                        IconButton(onClick = { onRemoveLeg(leg.matchId) }) {
                            Icon(Icons.Default.Close, contentDescription = "폴더 제거")
                        }
                    }
                }
            }
        }

        item {
            Card(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(14.dp),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface)
            ) {
                Column(
                    modifier = Modifier.padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp)
                ) {
                    Text("실시간 배당 계산기", fontSize = 15.sp, fontWeight = FontWeight.Bold)

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween
                    ) {
                        Text("총 조합 배당", color = MaterialTheme.colorScheme.onSurfaceVariant)
                        Text(
                            text = "${formatOdds(totalOdds)}배",
                            fontSize = 20.sp,
                            fontWeight = FontWeight.ExtraBold,
                            color = MaterialTheme.colorScheme.primary
                        )
                    }

                    OutlinedTextField(
                        value = stakeText,
                        onValueChange = { input -> stakeText = input.filter { it.isDigit() } },
                        label = { Text("투자 금액 (원)") },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )

                    Row(
                        modifier = Modifier.horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        listOf(10000L to "1만원", 30000L to "3만원", 50000L to "5만원", 100000L to "10만원").forEach { (amt, label) ->
                            FilterChip(
                                selected = stake == amt,
                                onClick = { stakeText = amt.toString() },
                                label = { Text(label, fontSize = 12.sp) }
                            )
                        }
                    }

                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(10.dp),
                        color = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.45f)
                    ) {
                        Column(
                            modifier = Modifier.padding(12.dp),
                            verticalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Text("예상 적중금", fontSize = 13.sp)
                                Text(formatWon(expectedPayout), fontSize = 15.sp, fontWeight = FontWeight.Bold)
                            }
                            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                                Text("예상 순수익", fontSize = 12.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                Text(
                                    "+${formatWon(expectedProfit)}",
                                    fontSize = 13.sp,
                                    fontWeight = FontWeight.SemiBold,
                                    color = MaterialTheme.colorScheme.primary
                                )
                            }
                        }
                    }

                    OutlinedTextField(
                        value = titleText,
                        onValueChange = { titleText = it },
                        label = { Text("조합 이름 (선택)") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    OutlinedTextField(
                        value = memoText,
                        onValueChange = { memoText = it },
                        label = { Text("메모 (선택)") },
                        modifier = Modifier.fillMaxWidth()
                    )

                    Button(
                        onClick = {
                            if (legs.isNotEmpty()) {
                                onSaveSlip(
                                    titleText.trim().ifEmpty { "${legs.size}폴더 수동 조합 (${formatOdds(totalOdds)}배)" },
                                    stake.coerceAtLeast(1000L),
                                    memoText.trim()
                                )
                                titleText = ""
                                memoText = ""
                            }
                        },
                        enabled = legs.isNotEmpty(),
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(10.dp)
                    ) {
                        Text("조합 보관함에 저장", fontWeight = FontWeight.Bold)
                    }
                }
            }
        }

        item { Spacer(modifier = Modifier.height(24.dp)) }
    }
}
