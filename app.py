import streamlit as st
import pandas as pd
import datetime
import FinanceDataReader as fdr
import concurrent.futures

# 페이지 기본 설정
st.set_page_config(page_title="주식 추천 및 백테스팅", layout="wide")

# =====================================================================
# 0. 고성능 진짜 업종/산업군 매핑 함수 (FDR 내부 데이터 기반으로 안정성 100%)
# =====================================================================
@st.cache_data(ttl=86400) # 하루 동안 수집 데이터 캐싱하여 속도 최적화
def get_true_industry_mapping():
    try:
        # 💡 안정적인 FDR의 KRX-DESC 데이터셋 직접 활용
        krx_desc = fdr.StockListing('KRX-DESC')
        
        # 데이터셋 변화에 대응하기 위해 컬럼명을 동적으로 식별하여 바인딩 (유연성 극대화)
        sector_col = 'Sector'
        if 'Sector' not in krx_desc.columns:
            for c in krx_desc.columns:
                if c in ['SectorName', '업종', '업종명']:
                    sector_col = c
                    break
        
        product_col = 'Industry'
        if 'Industry' not in krx_desc.columns:
            for c in krx_desc.columns:
                if c in ['PrincipalProduct', 'Product', 'Products', '주요제품', '주요제품명']:
                    product_col = c
                    break
        
        krx_desc['Clean_Sector'] = krx_desc[sector_col].fillna('') if sector_col in krx_desc.columns else ''
        krx_desc['Clean_Products'] = krx_desc[product_col].fillna('') if product_col in krx_desc.columns else ''
        
        # 실전 주식 시장의 테마 및 산업군 매핑을 위한 스마트 가공 로직 (Semantic Keywords Mapping)
        def clean_sector(row):
            sector = str(row['Clean_Sector']).lower()
            products = str(row['Clean_Products']).lower()
            
            # 💡 [버그 1 해결]: 불필요한 시장 소속부서명(행정 명칭)인 경우 일차적으로 필터링하여 오염 방지
            if any(x in sector for x in ['기업부', '소속부', '기부', '환기종목']):
                sector = ""
            
            # 테마 매핑 정밀화 알고리즘
            if '의료' in products or '의료' in sector or 'medical' in products:
                if '인공지능' in products or 'ai' in products or '소프트웨어' in products:
                    return "의료AI / 디지털헬스"
                return "의료기기 / 헬스케어"
            if '신약' in products or '바이오' in products or '치료제' in products or 'vaccine' in products or 'cell' in products:
                return "바이오 / 신약개발"
            if '반도체' in sector or '반도체' in products or 'semiconductor' in products:
                if '장비' in products or '공정' in products:
                    return "반도체 장비"
                return "반도체 소자/부품"
            if '로봇' in products or '로봇' in sector or 'robot' in products or '자동화' in products:
                return "로봇 / 자동화"
            if '배터리' in products or '이차전지' in products or '2차전지' in products or '양극재' in products or '음극재' in products or 'battery' in products:
                return "이차전지 / 소재"
            if '소프트웨어' in sector or 'it' in products or '플랫폼' in products or 'ai' in products or '인공지능' in products or 'software' in products:
                return "소프트웨어 / AI"
            if '의약품' in sector or '제약' in sector or 'pharm' in products:
                return "제약 / 의약품"
            if '통신' in sector or '5g' in products or '네트워크' in products or '광통신' in products:
                return "통신장비 / 5G"
            if '자동차' in sector or '자동차' in products or 'automotive' in products:
                if '부품' in products or 'parts' in products:
                    return "자동차 부품"
                return "자동차/모빌리티"
            if '화장품' in sector or '미용' in products or 'cosmetic' in products:
                return "화장품 / 뷰티"
            
            # 💡 [업그레이드]: 클래식 제조/기반 산업군을 꼼꼼하게 확장하여 미분류 비중을 대폭 하향 조정
            if '화학' in sector or '화학' in products or 'chemical' in products or '소재' in products:
                return "화학 / 신소재"
            if '기계' in sector or '기계' in products or '장비' in products or 'equipment' in products:
                return "일반 기계 / 장비"
            if '금속' in sector or '철강' in sector or 'metal' in products or 'steel' in products:
                return "철강 / 금속재료"
            if '음식' in sector or '식품' in products or '음료' in products or 'food' in products:
                return "음식료 / 식품"
            if '섬유' in sector or '의류' in products or '패션' in products or 'apparel' in products:
                return "섬유 / 패션의류"
            if '유통' in sector or '도매' in sector or '소매' in sector or 'retail' in products:
                return "유통 / 상사"
            if '건설' in sector or '토목' in products or 'construction' in products:
                return "건설 / 토목공학"
            if '금융' in sector or '지주' in sector or '보험' in sector or '증권' in sector:
                return "금융 / 지주사"
            if '게임' in products or '게임' in sector or 'game' in products or 'game' in sector:
                return "게임 / 게임 소프트웨어"
            if '엔터' in products or '콘텐츠' in products or '미디어' in sector or '방송' in sector:
                return "미디어 / 엔터테인먼트"
            if '에너지' in sector or '태양광' in products or '풍력' in products or '발전' in products:
                return "친환경 에너지 / 발전"
            
            # 가공되지 않은 전통 제조/서비스업은 단순 가공하여 반환
            simplified = sector.replace(' 제조업', '').replace('업', '').replace(' 서비스', '').strip()
            # 💡 행정용 부서 가공 찌꺼기 글자가 노출되는 현상을 완벽 차단
            return simplified if simplified and simplified not in ['기', '중견기', '벤처기', '우량기', '기술성장기', '소속부없음'] else "기타/미분류"

        krx_desc['True_Sector'] = krx_desc.apply(clean_sector, axis=1)
        return krx_desc[['Code', 'True_Sector']]
    except Exception as e:
        st.warning(f"업종 데이터 로드 실패: {e}")
        return None


# =====================================================================
# 1. 마켓 트렌드 및 종목 추출 구역 함수
# =====================================================================
def render_extraction_section():
    st.header("🔍 1. 종목 추출 구역 & 시장 기상도")
    
    col1, col2 = st.columns([3, 1])
    
    with col1:
        base_date = st.date_input("기준일을 선택하세요", datetime.date.today())
        min_amount_krw = st.slider("최소 거래대금 필터 (단위: 억원)", min_value=50, max_value=500, value=100, step=10, 
                                   help="값이 클수록 안전하지만 종목 수가 줄어듭니다. 바닥권 첫 반등을 노린다면 100~150억 수준이 적당합니다.")
        
    with col2:
        st.write("")
        st.write("")
        search_clicked = st.button("조건검색 실행")

    if search_clicked:
        try:
            start_idx_date = base_date - datetime.timedelta(days=40)
            kospi_df = fdr.DataReader('KS11', start_idx_date, base_date)
            kosdaq_df = fdr.DataReader('KQ11', start_idx_date, base_date)
            
            if len(kospi_df) >= 20 and len(kosdaq_df) >= 20:
                k_close = kospi_df.iloc[-1]['Close']
                k_ma20 = kospi_df['Close'].rolling(20).mean().iloc[-1]
                k_trend = "상승장 (안전)" if k_close > k_ma20 else "하락장 (위험)"
                
                q_close = kosdaq_df.iloc[-1]['Close']
                q_ma20 = kosdaq_df['Close'].rolling(20).mean().iloc[-1]
                q_trend = "상승장 (안전)" if q_close > q_ma20 else "하락장 (위험)"
                
                if k_close > k_ma20 and q_close > q_ma20:
                    st.success(f"☀️ **현재 시장 기상도 (안전):** 코스피와 코스닥 모두 20일선 위에 있습니다. (돌파/추세 매매 승률이 높은 구간입니다.)")
                elif k_close < k_ma20 and q_close < q_ma20:
                    st.error(f"⛈️ **현재 시장 기상도 (위험):** 코스피와 코스닥 모두 20일선 아래에 있습니다. (검색된 종목이 있더라도 매매를 쉬거나 비중을 대폭 줄이세요!)")
                else:
                    st.warning(f"⛅ **현재 시장 기상도 (혼조세):** 코스피 [{k_trend}] / 코스닥 [{q_trend}]. (시장 눈치 보기 구간입니다. 보수적 접근 권장)")
        except Exception as e:
            st.write("시장 지수 데이터를 불러오지 못했습니다.")
            
    return base_date, min_amount_krw, search_clicked


# =====================================================================
# 2. 추출 결과 구역 함수
# =====================================================================
def render_result_section(search_clicked, base_date, min_amount_krw):
    st.header("📊 2. 추출 결과 구역")
    
    if 'extracted_df' not in st.session_state:
        st.session_state.extracted_df = pd.DataFrame()

    if search_clicked:
        with st.spinner('시장 자금 쏠림 현상 및 주도주를 정밀 분석 중입니다... (약 10~15초 소요)'):
            try:
                krx_list = fdr.StockListing('KRX')
                
                # 컬럼 충돌 방지를 위해 기존 krx_list에 들어있는 Sector, Industry 컬럼 미리 드롭
                for col in ['Sector', 'Industry', 'True_Sector']:
                    if col in krx_list.columns:
                        krx_list = krx_list.drop(columns=[col])
                
                # 진짜 업종 매핑 데이터 결합
                true_industry = get_true_industry_mapping()
                if true_industry is not None:
                    krx_merged = pd.merge(krx_list, true_industry, on='Code', how='left')
                    krx_merged.rename(columns={'True_Sector': 'Sector'}, inplace=True)
                else:
                    krx_desc = fdr.StockListing('KRX-DESC')
                    krx_merged = pd.merge(krx_list, krx_desc[['Code', 'Sector']], on='Code', how='left')
                
                krx_merged = krx_merged[krx_merged['Market'].isin(['KOSPI', 'KOSDAQ'])]
                
                # 속도 개선을 위해 상위 250개 종목으로 유니버스 최적화
                top_universe = krx_merged.sort_values('Amount', ascending=False).head(250)
                
                results = []
                start_date = base_date - datetime.timedelta(days=120)
                
                progress_bar = st.progress(0)
                total_stocks = len(top_universe)
                completed = 0
                
                def fetch_and_check(row):
                    code = row['Code']
                    name = row['Name']
                    market = row['Market']
                    sector = row['Sector'] if pd.notna(row['Sector']) and row['Sector'] != "" else "기타/미분류"
                    try:
                        df = fdr.DataReader(code, start_date, base_date)
                        
                        if len(df) < 60:
                            return None
                            
                        df['MA20'] = df['Close'].rolling(window=20).mean()
                        df['MA60'] = df['Close'].rolling(window=60).mean()
                        
                        recent_60 = df.tail(60)
                        vwap_60 = (recent_60['Close'] * recent_60['Volume']).sum() / recent_60['Volume'].sum()
                        
                        history_60d = recent_60.iloc[:-1].copy()
                        history_60d['MA5_Vol'] = history_60d['Volume'].rolling(5).mean()
                        is_bull = history_60d['Close'] > history_60d['Open']
                        is_vol_surge = history_60d['Volume'] >= (history_60d['MA5_Vol'] * 2)
                        is_long_tail = (history_60d['High'] - history_60d['Close']) > (history_60d['Close'] - history_60d['Open'])
                        acc_count = (is_bull & is_vol_surge & is_long_tail).sum()
                        
                        today_data = df.iloc[-1]
                        prev_data = df.iloc[-2]
                        past_5days = df.iloc[-6:-1]
                        avg_vol_5d = past_5days['Volume'].mean()
                        
                        # 필터 조건들
                        cond_price_min = today_data['Close'] >= 2000
                        today_amount = today_data['Close'] * today_data['Volume']
                        cond_amount = today_amount >= (min_amount_krw * 100_000_000)
                        
                        cond_volume = (today_data['Volume'] >= avg_vol_5d * 1.5)
                        cond_price_min_rise = today_data['Close'] >= (today_data['Open'] * 1.03)
                        cond_price_max_rise = today_data['Close'] <= (prev_data['Close'] * 1.25)
                        cond_price = cond_price_min_rise and cond_price_max_rise
                        
                        vwap_ratio = today_data['Close'] / vwap_60
                        cond_vwap = 0.95 <= vwap_ratio <= 1.25
                        
                        body_length = today_data['Close'] - today_data['Open']
                        upper_tail = today_data['High'] - today_data['Close']
                        cond_tail = upper_tail < body_length
                        
                        cond_trend_60 = today_data['Close'] > today_data['MA60']
                        
                        if cond_price_min and cond_amount and cond_volume and cond_price and cond_vwap and cond_tail and cond_trend_60:
                            return {
                                '종목코드': code,
                                '종목명': name,
                                '매집봉(60일)': f"{int(acc_count)}회",
                                '섹터(업종)': sector,
                                '시장': market,
                                '종가': int(today_data['Close']),
                                '전일비상승률(%)': round(((today_data['Close'] / prev_data['Close']) - 1) * 100, 1),
                                'VWAP이격도(%)': round((vwap_ratio - 1) * 100, 1),
                                '거래대금(억)': int(today_amount / 100_000_000)
                            }
                    except Exception:
                        pass
                    return None

                with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
                    futures = [executor.submit(fetch_and_check, row) for _, row in top_universe.iterrows()]
                    for future in concurrent.futures.as_completed(futures):
                        completed += 1
                        progress_bar.progress(completed / total_stocks)
                        
                        res = future.result()
                        if res:
                            results.append(res)
                
                progress_bar.empty()
                
                if results:
                    final_df = pd.DataFrame(results)
                    final_df = final_df.sort_values(by=['매집봉(60일)', '거래대금(억)'], ascending=[False, False]).reset_index(drop=True)
                    st.session_state.extracted_df = final_df
                    st.success(f"검색 완료! 알고리즘(Band-pass Filter)을 통과한 유효 시그널: {len(final_df)}개")
                else:
                    st.session_state.extracted_df = pd.DataFrame()
                    st.warning("선택하신 기준일에 안전한 상승 조건을 만족하는 주도주가 없습니다.")

            except Exception as e:
                st.error(f"데이터 분석 중 오류가 발생했습니다: {e}")

    if not st.session_state.extracted_df.empty:
        st.dataframe(st.session_state.extracted_df, use_container_width=True, hide_index=True)
    else:
        st.info("기준일을 선택하고 '조건검색 실행' 버튼을 눌러주세요.")


# =====================================================================
# 3. 시뮬레이션 구역 함수
# =====================================================================
def render_simulation_section(base_date):
    st.header("📈 3. 시뮬레이션 구역")
    
    if 'extracted_df' not in st.session_state or st.session_state.extracted_df.empty:
        st.warning("먼저 1구역에서 종목을 추출해 주세요.")
        return

    st.info(f"💡 현재 렌더링된 종목들은 **{base_date}** (1구역 기준일) 장 마감 직후에 포착된 시그널입니다. 매수/매도일 설정 시 참고하세요.")

    st.subheader("종목 선택")
    stock_names = st.session_state.extracted_df['종목명'].tolist()
    
    for stock in stock_names:
        chk_key = f"chk_{stock}"
        if chk_key not in st.session_state:
            st.session_state[chk_key] = False

    def toggle_all():
        is_all_selected = st.session_state.select_all
        for s in stock_names:
            st.session_state[f"chk_{s}"] = is_all_selected

    st.checkbox("전체 선택", key="select_all", on_change=toggle_all)
    
    cols = st.columns(5)
    selected_stocks = []
    
    for i, stock in enumerate(stock_names):
        with cols[i % 5]:
            is_checked = st.checkbox(stock, key=f"chk_{stock}")
            if is_checked:
                selected_stocks.append(stock)
                
    st.divider()
    
    st.subheader("매수/매도 시뮬레이션")
    col1, col2, col3 = st.columns([2, 2, 1])
    
    with col1:
        buy_date = st.date_input("매수일", datetime.date.today() - datetime.timedelta(days=7))
    with col2:
        sell_date = st.date_input("매도일", datetime.date.today())
    with col3:
        st.write("")
        st.write("")
        calc_clicked = st.button("수익률 계산")

    if calc_clicked:
        if not selected_stocks:
            st.error("시뮬레이션할 종목을 최소 1개 이상 선택해 주세요.")
        else:
            with st.spinner("과거 주가 데이터를 바탕으로 수익률을 시뮬레이션 중입니다..."):
                extracted_df = st.session_state.extracted_df
                results = []
                
                for stock_name in selected_stocks:
                    code = extracted_df[extracted_df['종목명'] == stock_name]['종목코드'].values[0]
                    
                    try:
                        start_fetch_date = buy_date - datetime.timedelta(days=7)
                        df_sim = fdr.DataReader(code, start_fetch_date, sell_date)
                        
                        buy_mask = df_sim.index >= pd.to_datetime(buy_date)
                        if not buy_mask.any():
                            st.warning(f"{stock_name}: 선택한 기간 내 거래 데이터가 없습니다.")
                            continue
                            
                        actual_buy_idx = df_sim[buy_mask].index[0]
                        actual_buy_date_str = actual_buy_idx.strftime('%Y-%m-%d')
                        buy_price = df_sim.loc[actual_buy_idx, 'Open']
                        
                        prev_idx_loc = df_sim.index.get_loc(actual_buy_idx) - 1
                        gap_percent = 0
                        if prev_idx_loc >= 0:
                            prev_close = df_sim.iloc[prev_idx_loc]['Close']
                            gap_percent = ((buy_price / prev_close) - 1) * 100
                        
                        sell_price = df_sim.iloc[-1]['Close']
                        actual_sell_date = df_sim.index[-1].strftime('%Y-%m-%d')
                        
                        roi = ((sell_price - buy_price) / buy_price) * 100
                        
                        results.append({
                            '종목명': stock_name,
                            '실제 매수일': actual_buy_date_str,
                            '시가 갭(%)': round(gap_percent, 2),
                            '매수가(시가)': int(buy_price),
                            '실제 매도일': actual_sell_date,
                            '매도가(종가)': int(sell_price),
                            '수익률(%)': round(roi, 2)
                        })
                        
                    except Exception as e:
                        st.error(f"{stock_name} 처리 중 에러 발생: {e}")
                        
                if results:
                    res_df = pd.DataFrame(results)
                    st.success("🎯 수익률 시뮬레이션 완료! (시가 갭이 너무 높았던 종목은 주의하세요)")
                    
                    def color_roi(val):
                        color = '#ff4b4b' if val > 0 else ('#0068c9' if val < 0 else 'white')
                        return f'color: {color}; font-weight: bold;'
                        
                    styled_df = res_df.style.map(color_roi, subset=['수익률(%)'])
                    st.dataframe(styled_df, use_container_width=True, hide_index=True)
                    
                    avg_roi = res_df['수익률(%)'].mean()
                    st.metric(label="📊 선택 종목 평균 수익률", value=f"{avg_roi:.2f}%")


# =====================================================================
# 4. 개별 종목 정밀 분석 구역 (추세 전환 스코어링 적용)
# =====================================================================
def render_analysis_section():
    st.header("🔬 4. 개별 종목 정밀 분석 (추세 전환 스코어링)")
    st.markdown("특정 종목의 파형(차트)을 분석하여 **'새로운 추세의 시작(Buy)'**인지 **'추세의 끝물(Sell)'**인지 확률적으로 점수화합니다.")
    
    col1, col2 = st.columns([3, 1])
    with col1:
        target_stock = st.text_input("분석할 종목명 또는 종목코드를 입력하세요 (예: 삼성전자, 005930)")
    with col2:
        st.write("")
        st.write("")
        analyze_clicked = st.button("정밀 분석 실행")

    if analyze_clicked and target_stock:
        with st.spinner(f"'{target_stock}' 종목의 시계열 파형을 분석 중입니다..."):
            try:
                krx_list = fdr.StockListing('KRX')
                krx_list = krx_list[krx_list['Market'].isin(['KOSPI', 'KOSDAQ'])]
                
                if target_stock.isdigit():
                    code = target_stock
                    name = krx_list[krx_list['Code'] == code]['Name'].values[0] if not krx_list[krx_list['Code'] == code].empty else target_stock
                else:
                    matched = krx_list[krx_list['Name'] == target_stock]
                    if matched.empty:
                        st.error(f"'{target_stock}' 종목을 찾을 수 없습니다. 정확한 이름을 입력해주세요.")
                        return
                    code = matched['Code'].values[0]
                    name = target_stock

                end_date = datetime.date.today()
                start_date = end_date - datetime.timedelta(days=180)
                df = fdr.DataReader(code, start_date, end_date)
                
                if len(df) < 60:
                    st.warning("분석을 위한 과거 데이터(최소 60일)가 부족합니다.")
                    return

                current_price = df.iloc[-1]['Close']
                
                df['MA20'] = df['Close'].rolling(20).mean()
                df['MA60'] = df['Close'].rolling(60).mean()
                
                recent_60 = df.tail(60)
                vwap_60 = (recent_60['Close'] * recent_60['Volume']).sum() / recent_60['Volume'].sum()
                
                high_60 = recent_60['High'].max()

                score = 50
                reasons = []
                
                today = df.iloc[-1]
                prev = df.iloc[-2]
                
                # 1. VWAP 이격도 진단
                vwap_ratio = today['Close'] / vwap_60
                if 0.95 <= vwap_ratio <= 1.10:
                    score += 20
                    reasons.append("🟢 [초입 시그널] 주가가 세력 평단가(VWAP)와 매우 가까워 진입 리스크가 낮은 안전 구간입니다. (+20점)")
                elif vwap_ratio > 1.25:
                    score -= 20
                    reasons.append("🔴 [끝물 시그널] 세력 평단가 대비 너무 높게 떠있습니다. 세력의 차익실현(설거지) 주의 구간! (-20점)")
                    
                # 2. 60일선 저항 돌파 진단
                if today['Close'] > today['MA60'] and df.iloc[-4]['Close'] < df.iloc[-4]['MA60']:
                    score += 20
                    reasons.append("🟢 [초입 시그널] 오랫동안 짓누르던 60일선을 최근 3일 내에 강력하게 뚫고 올라왔습니다! (+20점)")
                elif today['Close'] > today['MA60'] and today['Close'] > today['MA20']:
                    score += 5
                    reasons.append("🟡 [추세 유지] 20일선과 60일선 위에서 정배열 상승 추세를 유지 중입니다. (+5점)")
                
                # 3. 시가 갭(Gap) 및 윗꼬리 진단
                gap_percent = ((today['Open'] / prev['Close']) - 1) * 100
                body_length = today['Close'] - today['Open']
                upper_tail = today['High'] - today['Close']
                
                if gap_percent < 2.0 and body_length > 0 and upper_tail < (body_length * 0.5):
                    score += 10
                    reasons.append("🟢 [초입 시그널] 아침 시가 갭이 낮게 시작하여 하루종일 양봉으로 밀어올린 건강한 수급입니다. (+10점)")
                elif gap_percent > 7.0 and upper_tail > body_length:
                    score -= 20
                    reasons.append("🔴 [끝물 시그널] 7% 이상 갭상승 출발 후 긴 윗꼬리를 달았습니다. 세력 이탈 시그널일 수 있습니다. (-20점)")
                
                # 4. 거래량 배수 진단
                vol_avg_20d = recent_60.tail(20)['Volume'].mean()
                if today['Volume'] >= (vol_avg_20d * 3):
                    score += 10
                    reasons.append("🟢 [초입 시그널] 1달 평균 대비 3배 이상의 강력한 거래량이 터지며 에너지가 발산되었습니다. (+10점)")
                    
                score = max(0, min(100, score))

                st.divider()
                st.subheader(f"📊 [{name}] 정밀 분석 리포트")
                
                st_col1, st_col2, st_col3 = st.columns(3)
                st_col1.metric("현재가", f"{int(current_price):,}원")
                st_col2.metric("세력 매집원가 (60일 VWAP)", f"{int(vwap_60):,}원", 
                               f"{((current_price/vwap_60)-1)*100:.1f}% 이격")
                
                ai_comment = "안전한 추세 초입! 매수 고려" if score >= 80 else ("세력 이탈/과열 주의! 매수 금지" if score < 40 else "추세 진행 중 (보유자 영역)")
                st_col3.metric("AI 추세 전환 점수", f"{score} / 100 점", ai_comment)

                st.markdown("### 🎯 매매 타점 전략")
                buy_target = int(max(vwap_60, df.iloc[-1]['MA20']))
                st.info(f"**권장 지지선(매수 타점):** {buy_target:,}원 부근")
                st.error(f"**목표 저항선(매도 타점):** {int(high_60):,}원 부근 (최근 60일 고점)")
                
                st.markdown("### 📝 점수 산출 사유 (알고리즘 진단)")
                for r in reasons:
                    st.write(r)

            except Exception as e:
                st.error(f"분석 중 오류가 발생했습니다: {e}")


# =====================================================================
# 5. 급등주 역설계 구역
# =====================================================================
def render_reverse_engineering_section():
    st.header("🧬 5. 급등주 역설계 (Reverse Engineering)")
    st.markdown("특정일에 급등한 종목들을 역추적하여, **'급등 전 1개월(20영업일)'** 간의 섹터 동향, 매집 흔적, 기술적 반등 여부를 입체적으로 분석합니다.")
    
    col1, col2 = st.columns([3, 1])
    with col1:
        target_date = st.date_input("역설계 분석을 진행할 날짜(급등 발생일)를 선택하세요", datetime.date.today() - datetime.timedelta(days=1), key='rev_date')
        min_surge_rate = st.slider("급등 판정 기준치 (%)", min_value=5.0, max_value=30.0, value=10.0, step=1.0,
                                   help="선택한 값 이상으로 당일 급등한 종목들만 필터링하여 DNA를 역설계합니다.")
    with col2:
        st.write("")
        st.write("")
        rev_clicked = st.button("역설계 분석 실행")

    if rev_clicked:
        with st.spinner(f"{target_date} 기준, {min_surge_rate}% 이상 급등한 종목들의 1개월 시계열 및 섹터 데이터를 분석 중입니다..."):
            try:
                krx_list = fdr.StockListing('KRX')
                
                # [버그 1 수정]: 5구역에서도 중복 컬럼 오류를 방지하기 위해 기존 Sector/Industry 미리 드롭
                for col in ['Sector', 'Industry', 'True_Sector']:
                    if col in krx_list.columns:
                        krx_list = krx_list.drop(columns=[col])
                
                # 수정된 업종 매핑 데이터 수집 및 결합
                true_industry = get_true_industry_mapping()
                if true_industry is not None:
                    krx_merged = pd.merge(krx_list, true_industry, on='Code', how='left')
                    krx_merged.rename(columns={'True_Sector': 'Sector'}, inplace=True)
                else:
                    krx_desc = fdr.StockListing('KRX-DESC')
                    krx_merged = pd.merge(krx_list, krx_desc[['Code', 'Sector']], on='Code', how='left')
                
                krx_merged = krx_merged[krx_merged['Market'].isin(['KOSPI', 'KOSDAQ'])]
                
                top_universe = krx_merged.sort_values('Amount', ascending=False).head(500)
                
                start_date = target_date - datetime.timedelta(days=120)
                results = []
                
                progress_bar = st.progress(0)
                total_stocks = len(top_universe)
                completed = 0
                
                def analyze_surge_dna(row):
                    code = row['Code']
                    name = row['Name']
                    sector = row['Sector'] if pd.notna(row['Sector']) and row['Sector'] != "" else "기타/미분류"
                    try:
                        df = fdr.DataReader(code, start_date, target_date)
                        
                        if len(df) < 65:
                            return None
                            
                        # 💡 [버그 2 핵심 수정]: `MA20` 및 `MA60` 연산을 `iloc` 추출 이전에 미리 실행하여 
                        # 추출된 Series(`target_data`)에 해당 지표 컬럼이 정상 누적되도록 함 (KeyError 방지!)
                        df['MA20'] = df['Close'].rolling(20).mean()
                        df['MA60'] = df['Close'].rolling(60).mean()
                        
                        target_data = df.iloc[-1]
                        d1_data = df.iloc[-2]
                        
                        surge_rate = ((target_data['Close'] / d1_data['Close']) - 1) * 100
                        if surge_rate < min_surge_rate:
                            return None 
                            
                        df_until_d1 = df.iloc[:-1].copy()
                        df_until_d1['MA60'] = df_until_d1['Close'].rolling(60).mean()
                        df_until_d1['MA5_Vol'] = df_until_d1['Volume'].rolling(5).mean()
                        
                        window_20d = df_until_d1.tail(20)
                        
                        is_bull = window_20d['Close'] > window_20d['Open']
                        is_vol_surge = window_20d['Volume'] >= (window_20d['MA5_Vol'] * 2)
                        is_long_tail = (window_20d['High'] - window_20d['Close']) > (window_20d['Close'] - window_20d['Open'])
                        acc_count_20d = (is_bull & is_vol_surge & is_long_tail).sum()
                        
                        d1_close = window_20d.iloc[-1]['Close']
                        d1_ma60 = window_20d.iloc[-1]['MA60']
                        tech_type = "낙폭과대 반등 (MA60 아래)" if d1_close < d1_ma60 else "추세 돌파 (MA60 위)"
                        
                        avg_vol_20d = window_20d['Volume'].mean()
                        vol_surge_ratio = target_data['Volume'] / avg_vol_20d if avg_vol_20d > 0 else 0
                        
                        # 💡 [요구사항 2 반영]: 5구역 추출 종목들에 대해 '내일 상승 예측 점수(AI 스코어)' 자동 연산
                        score_target = 50
                        
                        # 60일 VWAP 계산
                        recent_60_target = df.tail(60)
                        vwap_60_target = (recent_60_target['Close'] * recent_60_target['Volume']).sum() / recent_60_target['Volume'].sum()
                        
                        # 지표 1: VWAP 이격도 분석 (0~10% 가깝다면 초입)
                        vwap_ratio_target = target_data['Close'] / vwap_60_target
                        if 0.95 <= vwap_ratio_target <= 1.10:
                            score_target += 20
                        elif vwap_ratio_target > 1.25:
                            score_target -= 20
                            
                        # 지표 2: 60일선 저항 돌파 여부 (target_data['MA60']를 정상 탐색)
                        if target_data['Close'] > target_data['MA60'] and df.iloc[-4]['Close'] < df.iloc[-4]['MA60']:
                            score_target += 20
                        elif target_data['Close'] > target_data['MA60'] and target_data['Close'] > target_data['MA20']:
                            score_target += 5
                            
                        # 지표 3: 당일 시가 갭 및 윗꼬리 상태 분석 (갭이 낮고 꽉 찬 양봉일수록 초입)
                        gap_percent_target = ((target_data['Open'] / d1_data['Close']) - 1) * 100
                        body_length_target = target_data['Close'] - target_data['Open']
                        upper_tail_target = target_data['High'] - target_data['Close']
                        
                        if gap_percent_target < 2.0 and body_length_target > 0 and upper_tail_target < (body_length_target * 0.5):
                            score_target += 10
                        elif gap_percent_target > 7.0 and upper_tail_target > body_length_target:
                            score_target -= 20
                            
                        # 지표 4: 한달 평균 대비 거래량 폭발 배수
                        vol_avg_20d_target = recent_60_target.tail(20)['Volume'].mean()
                        if target_data['Volume'] >= (vol_avg_20d_target * 3):
                            score_target += 10
                            
                        score_target = max(0, min(100, score_target))
                        
                        # AI 진단 멘트 출력용
                        if score_target >= 80:
                            ai_diag = "🟢 추세초입 (Buy)"
                        elif score_target < 40:
                            ai_diag = "🔴 끝물경고 (Warning)"
                        else:
                            ai_diag = "🟡 추세진행 (Hold)"
                        
                        return {
                            '종목명': name,
                            '섹터': sector,
                            '유형': tech_type,
                            '당일 급등률(%)': round(surge_rate, 2),
                            '[1개월] 매집봉': int(acc_count_20d),
                            '[1개월] 평균대비 폭발(배)': round(vol_surge_ratio, 1),
                            '내일 상승 예측 점수': int(score_target), 
                            'AI 진단': ai_diag                    
                        }
                    except Exception as e:
                        pass
                    return None

                with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
                    futures = [executor.submit(analyze_surge_dna, row) for _, row in top_universe.iterrows()]
                    for future in concurrent.futures.as_completed(futures):
                        completed += 1
                        progress_bar.progress(completed / total_stocks)
                        res = future.result()
                        if res:
                            results.append(res)
                            
                progress_bar.empty()
                
                if results:
                    res_df = pd.DataFrame(results)
                    # 내일 상승 예측 점수 기준으로 하향식 다중 정렬
                    res_df = res_df.sort_values(by=['내일 상승 예측 점수', '당일 급등률(%)'], ascending=[False, False]).reset_index(drop=True)
                    
                    st.success(f"🎯 {target_date} 기준, {min_surge_rate}% 이상 급등한 종목 {len(res_df)}개의 1개월 데이터 역설계 완료!")
                    
                    st.markdown("### 🌊 당일 섹터(테마) 동조화 분석")
                    st.info("같은 날 특정 섹터의 종목들이 동시다발적으로 급등했다면, 단순 기술적 반등이 아닌 '거시적 테마 자금'이 유입된 것입니다.")
                    sector_counts = res_df['섹터'].value_counts().reset_index()
                    sector_counts.columns = ['섹터', '급등 종목 수']
                    multi_surge_sectors = sector_counts[sector_counts['급등 종목 수'] > 1]
                    
                    if not multi_surge_sectors.empty:
                        st.dataframe(multi_surge_sectors, use_container_width=True, hide_index=True)
                    else:
                        st.write("뚜렷한 섹터 쏠림 현상(동일 섹터 내 2개 이상 급등)은 관찰되지 않았습니다. 개별 호재에 의한 상승일 확률이 높습니다.")
                    
                    st.markdown("### 📊 급등주들의 1개월 궤적 (통계 요약)")
                    c1, c2, c3 = st.columns(3)
                    
                    avg_acc = res_df['[1개월] 매집봉'].mean()
                    trend_ratio = (res_df['유형'] == '추세 돌파 (MA60 위)').mean() * 100
                    avg_vol_surge = res_df['[1개월] 평균대비 폭발(배)'].mean()
                    
                    c1.metric("1개월 평균 매집봉 횟수", f"{avg_acc:.1f}회", help="급등 전 1달 동안 세력이 몇 번이나 간을 보았는가?")
                    c2.metric("정배열 추세 돌파 비율", f"{trend_ratio:.0f}%", help="낙폭과대 반등이 아닌, 중장기 저항선(60일선) 위에서 쏜 종목의 비율")
                    c3.metric("평균 거래량 폭발 배수", f"{avg_vol_surge:.1f}배", help="평소 1달치 평균 거래량 대비 당일 몇 배의 자금이 터졌는가?")
                    
                    st.markdown("### 🧬 급등주 개별 DNA 데이터 (1개월 시계열 분석)")
                    
                    # 점수 및 진단 결과에 맞게 조건부 색상 지정 (가독성 향상)
                    def color_score_and_diag(val):
                        if '초입' in str(val) or (isinstance(val, int) and val >= 80):
                            return 'color: #ff4b4b; font-weight: bold;'
                        elif '경고' in str(val) or (isinstance(val, int) and val < 40):
                            return 'color: #0068c9; font-weight: bold;'
                        return 'color: #f5f5f5;'
                        
                    styled_res_df = res_df.style.map(color_score_and_diag, subset=['내일 상승 예측 점수', 'AI 진단'])
                    st.dataframe(styled_res_df, use_container_width=True, hide_index=True)
                else:
                    st.warning(f"선택하신 날짜에 {min_surge_rate}% 이상 급등한 종목이 없거나 데이터를 불러올 수 없습니다.")
                    
            except Exception as e:
                st.error(f"역설계 분석 중 오류가 발생했습니다: {e}")

# =====================================================================
# 메인 함수
# =====================================================================
def main():
    st.title("🎯 당일 급등주 포착 및 백테스팅 대시보드")
    st.markdown("전원설비 이상탐지 알고리즘 기법을 응용한 주식 변동성 분석 시스템")
    st.divider()
    
    base_date, min_amount_krw, search_clicked = render_extraction_section()
    st.write("")
    
    render_result_section(search_clicked, base_date, min_amount_krw)
    st.write("")
    
    render_simulation_section(base_date)
    st.write("")
    
    render_analysis_section()
    st.write("")
    
    render_reverse_engineering_section()

if __name__ == "__main__":
    main()