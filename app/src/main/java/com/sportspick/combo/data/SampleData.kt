package com.sportspick.combo.data

import com.sportspick.combo.model.MatchItem
import com.sportspick.combo.model.PickOption
import com.sportspick.combo.model.PickStyle

object SampleData {
    fun initialMatches(): List<MatchItem> = listOf(
        MatchItem(
            id = "m-chelsea-villa",
            league = "EPL",
            kickoff = "05:00",
            dateLabel = "2026-12-22 새벽",
            homeTeam = "첼시",
            awayTeam = "애스턴 빌라",
            summary = "빌라의 역습 전환 속도와 양팀 최근 득점 기세를 고려하면 난타전 또는 빌라 무패 접근이 유효합니다.",
            picks = listOf(
                PickOption(
                    id = "p-cv-1",
                    label = "빌라 X2",
                    odds = 1.80,
                    style = PickStyle.BALANCED,
                    note = "원정 역습 효율과 중원 압박 유지력 기반 무패 접근",
                    risk = "첼시 홈 초반 선제골 허용 시 수비 라인 흔들림 주의"
                ),
                PickOption(
                    id = "p-cv-2",
                    label = "오버 3.5",
                    odds = 2.30,
                    style = PickStyle.GOALS,
                    note = "양팀 전환 속도와 세트피스 실점률 기준 고득점 기대",
                    risk = "후반 중반 이후 보수적 운영 시 2~3골에서 마감 가능"
                ),
                PickOption(
                    id = "p-cv-3",
                    label = "양팀득점 Yes",
                    odds = 1.50,
                    style = PickStyle.GOALS,
                    note = "공격 전개 루트와 양팀 최근 수비 불안을 반영한 핵심 픽",
                    risk = "초반 저득점 교착이 길어질 경우 변수 발생"
                ),
                PickOption(
                    id = "p-cv-4",
                    label = "첼시 승",
                    odds = 2.00,
                    style = PickStyle.HIGH_VALUE,
                    note = "홈 점유율 우위와 측면 돌파 강점을 살린 정배 반등 시도",
                    risk = "뒷공간 침투 허용 및 결정력 기복 리스크"
                )
            )
        ),
        MatchItem(
            id = "m-bilbao-betis",
            league = "라리가",
            kickoff = "05:00",
            dateLabel = "2026-12-22 새벽",
            homeTeam = "아틀레틱 빌바오",
            awayTeam = "레알 베티스",
            summary = "산 마메스 홈 강점이 뚜렷한 빌바오와 탄탄한 전환 수비를 갖춘 베티스의 팽팽한 저득점 공방전입니다.",
            picks = listOf(
                PickOption(
                    id = "p-bb-1",
                    label = "빌바오 승",
                    odds = 1.90,
                    style = PickStyle.BALANCED,
                    note = "홈 압박 강도와 측면 에너지 레벨 우위",
                    risk = "베티스 지공 수비에 막혀 무승부로 흘러갈 가능성"
                ),
                PickOption(
                    id = "p-bb-2",
                    label = "언더 2.5",
                    odds = 2.20,
                    style = PickStyle.BALANCED,
                    note = "양팀 중원 몸싸움과 전술적 탐색전 성향 반영",
                    risk = "초반 세트피스 실점 시 오픈 게임 전환 위험"
                ),
                PickOption(
                    id = "p-bb-3",
                    label = "무",
                    odds = 3.76,
                    style = PickStyle.HIGH_VALUE,
                    note = "접전 양상에서 1-1 또는 0-0 분할 가능성 고배당 가치",
                    risk = "후반 추가시간 체력 저하에 따른 결승골 변수"
                ),
                PickOption(
                    id = "p-bb-4",
                    label = "베티스 승",
                    odds = 3.04,
                    style = PickStyle.HIGH_VALUE,
                    note = "역습 결정력과 세트피스 한 방을 노린 고배당 시나리오",
                    risk = "홈팀의 지속적인 크로스·압박 버티기 부담"
                )
            )
        ),
        MatchItem(
            id = "m-trabzon-kocaeli",
            league = "튀르키예",
            kickoff = "02:00",
            dateLabel = "2026-12-22 새벽",
            homeTeam = "트라브존스포르",
            awayTeam = "코자엘리스포르",
            summary = "홈 전력 차가 뚜렷한 트라브존 우세 경기이며, 상대 역습 득점 가능성도 함께 열어두면 좋습니다.",
            picks = listOf(
                PickOption(
                    id = "p-tk-1",
                    label = "트라브존 승",
                    odds = 1.40,
                    style = PickStyle.BALANCED,
                    note = "홈 승률과 스쿼드 퀄리티 격차가 큰 안정 축",
                    risk = "저배당 축 특성상 이변 발생 시 조합 전체 손실"
                ),
                PickOption(
                    id = "p-tk-2",
                    label = "양팀득점 Yes",
                    odds = 1.76,
                    style = PickStyle.GOALS,
                    note = "트라브존의 공격 지향 라인업과 수비 뒷공간 노출 반영",
                    risk = "코자엘리스포르가 슈팅 기회를 못 살릴 경우 미적중"
                )
            )
        ),
        MatchItem(
            id = "m-famalicao-porto",
            league = "포르투갈",
            kickoff = "05:45",
            dateLabel = "2026-12-22 새벽",
            homeTeam = "파말리캉",
            awayTeam = "FC 포르투",
            summary = "전력상 포르투가 앞서지만 원정 일정과 파말리캉의 홈 저항력을 함께 체크해야 합니다.",
            picks = listOf(
                PickOption(
                    id = "p-fp-1",
                    label = "포르투 승",
                    odds = 1.37,
                    style = PickStyle.BALANCED,
                    note = "리그 상위권 전력·결정력 우위 기반 기본 축",
                    risk = "원정 선제 실점 시 밀집 수비 공략 난항 가능"
                ),
                PickOption(
                    id = "p-fp-2",
                    label = "오버 1.5",
                    odds = 1.25,
                    style = PickStyle.GOALS,
                    note = "최소 2골 이상 기대치가 높은 저리스크 보조 폴더",
                    risk = "배당 대비 기여도가 낮아 3~4폴더 구성에 적합"
                ),
                PickOption(
                    id = "p-fp-3",
                    label = "파말리캉 1X",
                    odds = 2.75,
                    style = PickStyle.HIGH_VALUE,
                    note = "포르투 원정 변수와 홈팀의 단단한 조직력을 노린 역발상 픽",
                    risk = "전력 차가 그대로 드러날 경우 후반 대량 실점 위험"
                )
            )
        ),
        MatchItem(
            id = "m-arsenal-brighton",
            league = "EPL",
            kickoff = "23:00",
            dateLabel = "2026-12-22 밤",
            homeTeam = "아스널",
            awayTeam = "브라이튼",
            summary = "홈 세트피스 강점이 뚜렷한 아스널 우세 구도지만 브라이튼의 빌드업 탈압박 변수를 체크해야 합니다.",
            picks = listOf(
                PickOption(
                    id = "p-ab-1",
                    label = "아스널 승",
                    odds = 1.55,
                    style = PickStyle.BALANCED,
                    note = "홈 실점 억제력과 세트피스 득점력 우위",
                    risk = "브라이튼 측면 전환에 의한 실점 변수"
                ),
                PickOption(
                    id = "p-ab-2",
                    label = "양팀득점 Yes",
                    odds = 1.82,
                    style = PickStyle.GOALS,
                    note = "브라이튼 원정 공격 전개력 기반 양득 접근",
                    risk = "아스널이 무실점 지배 경기를 펼칠 가능성"
                )
            )
        ),
        MatchItem(
            id = "m-liverpool-newcastle",
            league = "EPL",
            kickoff = "04:30",
            dateLabel = "2026-12-23 새벽",
            homeTeam = "리버풀",
            awayTeam = "뉴캐슬",
            summary = "안필드 특유의 높은 템포 압박과 양팀 공격진의 화력으로 다득점 기대치가 높은 매치업입니다.",
            picks = listOf(
                PickOption(
                    id = "p-ln-1",
                    label = "오버 2.5",
                    odds = 1.58,
                    style = PickStyle.GOALS,
                    note = "전방 압박과 빠른 공수 전환으로 슈팅 수 다량 발생 기대",
                    risk = "중원 소모전 길어질 경우 2골 이하 변수"
                ),
                PickOption(
                    id = "p-ln-2",
                    label = "리버풀 승",
                    odds = 1.62,
                    style = PickStyle.BALANCED,
                    note = "홈 승률 및 후반 교체 자원 화력 우위",
                    risk = "뉴캐슬 세트피스 선제골 리스크"
                ),
                PickOption(
                    id = "p-ln-3",
                    label = "뉴캐슬 X2",
                    odds = 2.35,
                    style = PickStyle.HIGH_VALUE,
                    note = "원정 역습 한 방을 노린 고배당 분산 카드",
                    risk = "후반 체력 저하 시 수비 간격 벌어짐 주의"
                )
            )
        ),
        MatchItem(
            id = "m-mancity-tottenham",
            league = "EPL",
            kickoff = "05:00",
            dateLabel = "2026-12-23 새벽",
            homeTeam = "맨체스터 시티",
            awayTeam = "토트넘",
            summary = "점유율 vs 직선 역습의 클래식 구도로, 수비 라인이 높아 양팀 득점 흐름이 강하게 열립니다.",
            picks = listOf(
                PickOption(
                    id = "p-mt-1",
                    label = "양팀득점 Yes",
                    odds = 1.54,
                    style = PickStyle.GOALS,
                    note = "토트넘의 높은 라인과 역습 스피드, 시티의 결정력 조합",
                    risk = "시티의 일방적 주도 시 상대 결정력 변수"
                ),
                PickOption(
                    id = "p-mt-2",
                    label = "오버 3.5",
                    odds = 2.15,
                    style = PickStyle.GOALS,
                    note = "최근 맞대결 다득점 흐름 반영",
                    risk = "라인을 내린 수비적 운영 시 3골 이내 마감 가능"
                )
            )
        ),
        MatchItem(
            id = "m-real-sevilla",
            league = "라리가",
            kickoff = "05:00",
            dateLabel = "2026-12-23 새벽",
            homeTeam = "레알 마드리드",
            awayTeam = "세비야",
            summary = "베르나베우 홈에서 레알의 공격 전환 속도와 개인 기량 차이가 크게 작용하는 경기입니다.",
            picks = listOf(
                PickOption(
                    id = "p-rs-1",
                    label = "레알 승",
                    odds = 1.33,
                    style = PickStyle.BALANCED,
                    note = "홈 승률과 스쿼드 퀄리티 격차가 큰 안정 축",
                    risk = "저배당 축 특성상 조합 수익률 기여 제한"
                ),
                PickOption(
                    id = "p-rs-2",
                    label = "오버 2.5",
                    odds = 1.60,
                    style = PickStyle.GOALS,
                    note = "홈 다득점 기대치와 세비야 원정 실점 추이 반영",
                    risk = "전반 득점이 늦어질 경우 템포 저하 가능"
                )
            )
        ),
        MatchItem(
            id = "m-barca-atletico",
            league = "라리가",
            kickoff = "05:00",
            dateLabel = "2026-12-23 새벽",
            homeTeam = "바르셀로나",
            awayTeam = "아틀레티코 마드리드",
            summary = "라리가 상위권 빅매치로 전술적 완성도가 높은 양팀의 치열한 중원 싸움이 예상됩니다.",
            picks = listOf(
                PickOption(
                    id = "p-ba-1",
                    label = "양팀득점 Yes",
                    odds = 1.68,
                    style = PickStyle.GOALS,
                    note = "바르셀로나 홈 공격력과 아틀레티코의 날카로운 전환",
                    risk = "빅매치 특유의 조심스러운 운영 가능성"
                ),
                PickOption(
                    id = "p-ba-2",
                    label = "무",
                    odds = 3.45,
                    style = PickStyle.HIGH_VALUE,
                    note = "팽팽한 전력 밸런스 기준 무승부 고배당 가치",
                    risk = "후반 막판 결승골 변수"
                )
            )
        ),
        MatchItem(
            id = "m-inter-lazio",
            league = "세리에A",
            kickoff = "04:45",
            dateLabel = "2026-12-22 새벽",
            homeTeam = "인터 밀란",
            awayTeam = "라치오",
            summary = "인테르의 안정적인 공수 밸런스가 돋보이며 라치오의 측면 전환 대응이 승부처입니다.",
            picks = listOf(
                PickOption(
                    id = "p-il-1",
                    label = "인테르 승",
                    odds = 1.68,
                    style = PickStyle.BALANCED,
                    note = "산 시로 홈 조직력과 윙백 공격 가담 우위",
                    risk = "라치오 역습 허용 시 선제 실점 부담"
                ),
                PickOption(
                    id = "p-il-2",
                    label = "언더 2.5",
                    odds = 2.05,
                    style = PickStyle.BALANCED,
                    note = "세리에A 상위권 맞대결 특유의 견고한 수비 집중력",
                    risk = "초반 실점 시 경기 템포 급상승 가능"
                )
            )
        ),
        MatchItem(
            id = "m-milan-roma",
            league = "세리에A",
            kickoff = "04:45",
            dateLabel = "2026-12-23 새벽",
            homeTeam = "AC 밀란",
            awayTeam = "AS 로마",
            summary = "측면 돌파력이 강한 밀란과 세트피스 수비력이 좋은 로마의 팽팽한 중상위권 대결입니다.",
            picks = listOf(
                PickOption(
                    id = "p-mr-1",
                    label = "밀란 1X",
                    odds = 1.32,
                    style = PickStyle.BALANCED,
                    note = "홈 무패 흐름 기반 안전 보조 폴더",
                    risk = "배당이 낮아 3~4폴더 조합 시에만 효율적"
                ),
                PickOption(
                    id = "p-mr-2",
                    label = "양팀득점 Yes",
                    odds = 1.74,
                    style = PickStyle.GOALS,
                    note = "양팀 최근 수비 집중력 기복 반영",
                    risk = "지공 위주 소모전 시 저득점 마감"
                ),
                PickOption(
                    id = "p-mr-3",
                    label = "무",
                    odds = 3.30,
                    style = PickStyle.HIGH_VALUE,
                    note = "전력 차가 크지 않은 접전 양상 무승부 픽",
                    risk = "교체 자원 화력 차에 의한 후반 승부"
                )
            )
        ),
        MatchItem(
            id = "m-napoli-juve",
            league = "세리에A",
            kickoff = "02:00",
            dateLabel = "2026-12-23 새벽",
            homeTeam = "나폴리",
            awayTeam = "유벤투스",
            summary = "실리 축구 중심의 접전 양상이 잦은 라이벌 매치로 언더 및 저득점 무승부 시나리오가 유력합니다.",
            picks = listOf(
                PickOption(
                    id = "p-nj-1",
                    label = "언더 2.5",
                    odds = 1.66,
                    style = PickStyle.BALANCED,
                    note = "양팀 수비 라인 집중도와 신중한 경기 운영",
                    risk = "페널티킥·세트피스 변수로 조기 균열 가능"
                ),
                PickOption(
                    id = "p-nj-2",
                    label = "나폴리 승",
                    odds = 2.18,
                    style = PickStyle.HIGH_VALUE,
                    note = "홈 관중 분위기와 전방 압박 우위 노림수",
                    risk = "유벤투스의 밀집 수비 공략 실패 리스크"
                )
            )
        ),
        MatchItem(
            id = "m-bayern-leipzig",
            league = "분데스리가",
            kickoff = "04:30",
            dateLabel = "2026-12-22 새벽",
            homeTeam = "바이에른 뮌헨",
            awayTeam = "RB 라이프치히",
            summary = "분데스리가 대표 화력전 매치업으로 빠른 템포의 다득점 흐름이 기대됩니다.",
            picks = listOf(
                PickOption(
                    id = "p-bl-1",
                    label = "뮌헨 승",
                    odds = 1.48,
                    style = PickStyle.BALANCED,
                    note = "알리안츠 아레나 홈 지배력 및 결정력 우위",
                    risk = "라이프치히 역습에 의한 멀티 실점 변수"
                ),
                PickOption(
                    id = "p-bl-2",
                    label = "오버 3.5",
                    odds = 2.10,
                    style = PickStyle.GOALS,
                    note = "양팀 공격 지향 전술과 전환 속도 반영",
                    risk = "후반 리드 시 템포 조절로 3골 마감 가능"
                )
            )
        ),
        MatchItem(
            id = "m-dortmund-leverkusen",
            league = "분데스리가",
            kickoff = "04:30",
            dateLabel = "2026-12-23 새벽",
            homeTeam = "도르트문트",
            awayTeam = "레버쿠젠",
            summary = "지그날 이두나 파크 홈 강점과 레버쿠젠의 조직적 압박이 맞부딪히는 고득점 후보 경기입니다.",
            picks = listOf(
                PickOption(
                    id = "p-dl-1",
                    label = "양팀득점 Yes",
                    odds = 1.52,
                    style = PickStyle.GOALS,
                    note = "양팀 모두 전방 압박 및 뒷공간 허용 빈도 높음",
                    risk = "초반 1-0 교착 장기화 시 변수"
                ),
                PickOption(
                    id = "p-dl-2",
                    label = "레버쿠젠 승",
                    odds = 2.45,
                    style = PickStyle.HIGH_VALUE,
                    note = "후반 중반 이후 체력·전술 완성도 우위",
                    risk = "원정 홈팬 분위기 압박 및 실점 리스크"
                )
            )
        ),
        MatchItem(
            id = "m-psg-lyon",
            league = "리그1",
            kickoff = "05:00",
            dateLabel = "2026-12-22 새벽",
            homeTeam = "PSG",
            awayTeam = "리옹",
            summary = "파리 홈에서 PSG의 점유율·속도 우위가 뚜렷하며 리옹도 역습 득점력을 갖추고 있습니다.",
            picks = listOf(
                PickOption(
                    id = "p-pl-1",
                    label = "PSG 승",
                    odds = 1.42,
                    style = PickStyle.BALANCED,
                    note = "리그 최상위 화력과 홈 우위",
                    risk = "주중 일정 누적에 따른 로테이션 변수"
                ),
                PickOption(
                    id = "p-pl-2",
                    label = "오버 2.5",
                    odds = 1.50,
                    style = PickStyle.GOALS,
                    note = "홈 평균 득점 기대치와 열린 경기 성향",
                    risk = "리옹이 수비 라인을 극단적으로 낮출 경우"
                )
            )
        ),
        MatchItem(
            id = "m-monaco-marseille",
            league = "리그1",
            kickoff = "04:00",
            dateLabel = "2026-12-23 새벽",
            homeTeam = "AS 모나코",
            awayTeam = "마르세유",
            summary = "리그1 상위권 라이벌전으로 공방전이 활발해 양팀 득점과 고배당 승부처가 공존합니다.",
            picks = listOf(
                PickOption(
                    id = "p-mm-1",
                    label = "양팀득점 Yes",
                    odds = 1.60,
                    style = PickStyle.GOALS,
                    note = "양팀 공격 전환 속도와 수비 흔들림 반영",
                    risk = "퇴장·세트피스 변수에 의한 흐름 급변"
                ),
                PickOption(
                    id = "p-mm-2",
                    label = "모나코 승",
                    odds = 2.25,
                    style = PickStyle.HIGH_VALUE,
                    note = "홈 전방 압박 강도 우위",
                    risk = "마르세유 측면 역습 실점 위험"
                )
            )
        ),
        MatchItem(
            id = "m-benfica-sporting",
            league = "포르투갈",
            kickoff = "05:30",
            dateLabel = "2026-12-23 새벽",
            homeTeam = "벤피카",
            awayTeam = "스포르팅 CP",
            summary = "리스본 더비 특유의 치열한 에너지 레벨과 높은 득점 기대치가 겹치는 빅매치입니다.",
            picks = listOf(
                PickOption(
                    id = "p-bs-1",
                    label = "오버 2.5",
                    odds = 1.72,
                    style = PickStyle.GOALS,
                    note = "공격 템포가 빠른 더비 매치업",
                    risk = "과열 양상으로 파울·중단 잦아질 경우"
                ),
                PickOption(
                    id = "p-bs-2",
                    label = "벤피카 1X",
                    odds = 1.48,
                    style = PickStyle.BALANCED,
                    note = "홈 이점을 반영한 무패 안정 접근",
                    risk = "스포르팅 전방 결정력 폭발 변수"
                )
            )
        ),
        MatchItem(
            id = "m-galata-fener",
            league = "튀르키예",
            kickoff = "02:00",
            dateLabel = "2026-12-23 새벽",
            homeTeam = "갈라타사라이",
            awayTeam = "페네르바체",
            summary = "이스탄불 더비로 홈 응원 열기와 공격적 전술로 변동성과 배당 매력이 모두 큽니다.",
            picks = listOf(
                PickOption(
                    id = "p-gf-1",
                    label = "양팀득점 Yes",
                    odds = 1.64,
                    style = PickStyle.GOALS,
                    note = "더비 특성상 양팀 모두 공격적으로 나설 가능성 높음",
                    risk = "초반 경고 누적 및 소모전 변수"
                ),
                PickOption(
                    id = "p-gf-2",
                    label = "갈라타사라이 승",
                    odds = 2.15,
                    style = PickStyle.HIGH_VALUE,
                    note = "홈 성적과 후반 압도력 기반 가치 픽",
                    risk = "더비 특유의 이변 및 PK 변수"
                )
            )
        )
    )
}
