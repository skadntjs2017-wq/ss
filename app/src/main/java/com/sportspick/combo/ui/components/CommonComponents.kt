package com.sportspick.combo.ui.components

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.sportspick.combo.model.ComboStatus
import com.sportspick.combo.model.PickStyle
import java.text.NumberFormat
import java.util.Locale

fun formatOdds(value: Double): String = String.format(Locale.US, "%.2f", value)

fun formatWon(amount: Long): String {
    val nf = NumberFormat.getNumberInstance(Locale.KOREA)
    return "${nf.format(amount)}원"
}

@Composable
fun StyleBadge(style: PickStyle) {
    val (bg, fg) = when (style) {
        PickStyle.BALANCED -> Color(0xFF10B981).copy(alpha = 0.16f) to Color(0xFF10B981)
        PickStyle.GOALS -> Color(0xFF38BDF8).copy(alpha = 0.16f) to Color(0xFF38BDF8)
        PickStyle.HIGH_VALUE -> Color(0xFFF59E0B).copy(alpha = 0.16f) to Color(0xFFF59E0B)
    }
    Box(
        modifier = Modifier
            .background(bg, RoundedCornerShape(6.dp))
            .padding(horizontal = 7.dp, vertical = 3.dp)
    ) {
        Text(
            text = style.label,
            color = fg,
            fontSize = 10.sp,
            fontWeight = FontWeight.SemiBold
        )
    }
}

@Composable
fun StatusBadge(status: ComboStatus) {
    val (bg, fg) = when (status) {
        ComboStatus.PENDING -> Color(0xFF94A3B8).copy(alpha = 0.18f) to Color(0xFF94A3B8)
        ComboStatus.HIT -> Color(0xFF10B981).copy(alpha = 0.18f) to Color(0xFF10B981)
        ComboStatus.MISS -> Color(0xFFEF4444).copy(alpha = 0.18f) to Color(0xFFEF4444)
    }
    Box(
        modifier = Modifier
            .background(bg, RoundedCornerShape(999.dp))
            .padding(horizontal = 9.dp, vertical = 3.dp)
    ) {
        Text(
            text = status.label,
            color = fg,
            fontSize = 11.sp,
            fontWeight = FontWeight.Bold
        )
    }
}

@Composable
fun DisclaimerBanner(modifier: Modifier = Modifier) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.65f),
        shape = RoundedCornerShape(10.dp)
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = "안내",
                fontSize = 10.sp,
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.primary
            )
            Text(
                text = "본 앱은 경기 데이터 정리 및 조합 배당 계산을 돕는 참고용 분석 도구이며 실제 적중이나 수익을 보장하지 않습니다.",
                fontSize = 11.sp,
                lineHeight = 15.sp,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}
