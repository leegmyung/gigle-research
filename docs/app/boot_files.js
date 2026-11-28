// 첫 진입(db.js bootstrapData)에 받을 파일 고르기 — 순수 함수, tests/js/boot_files.test.mjs

/**
 * signals 를 Parquet 판(signals.parquet, 약 0.33MB)으로 읽어도 되나 — CSV(약 4MB) 대신.
 * scripts/update_meta_extras.py 가 CSV 보다 오래되지 않고 행 수가 같은 Parquet 만 extras_rows 에 적는다.
 * 여기서도 meta.rows.signals(export_lab_data 가 적은 행 수)와 한 번 더 맞춰 본다 — 다르면 CSV.
 * @param {{ rows?: {signals?: number}, extras_rows?: Record<string, number|boolean> } | null} meta
 */
export function signalsParquetOk(meta) {
  const want = Number(meta?.rows?.signals);
  const have = meta?.extras_rows?.['signals.parquet'];
  return Number.isFinite(want) && want > 0 && typeof have === 'number' && have === want;
}

// ---------- 앱 날씬한 파일 (scripts/app_slim_data.py → lab/data/app/, meta.json app_slim) ----------
// 첫 화면은 core(signals·teams·links 중 홈·발굴·차트에 필요한 줄)만 받고, rest 는 그린 뒤 뒤에서·필요한 화면에서 받는다.

const SLIM_TABLES = ['signals', 'teams', 'links'];
/** rest 없이도 숫자가 같은 화면 (기본 설정일 때) — 나머지 화면은 rest 를 받은 뒤 그린다 */
const CORE_SAFE_ROUTES = new Set(['today', 'candidates', 'charts', 'venues', 'venue', 'alerts', 'help']);

/**
 * 날씬한 파일을 믿어도 되나: 지금 랩 데이터(generated_at·data_end)로 만들었고, 표마다 core+rest = meta.rows.
 * @param {{generated_at?: string, data_end?: string, rows?: Record<string, number>, app_slim?: object} | null} meta
 */
export function appSlimOk(meta) {
  const s = meta?.app_slim;
  if (!s || !meta.generated_at || s.source_generated_at !== meta.generated_at || s.data_end !== meta.data_end) return false;
  return SLIM_TABLES.every((t) => {
    const want = Number(meta.rows?.[t]);
    const core = Number(s.rows?.[`${t}_core`]);
    const rest = Number(s.rows?.[`${t}_rest`]);
    return Number.isFinite(want) && Number.isFinite(core) && Number.isFinite(rest) && core + rest === want;
  });
}

/** 첫 진입에 받을 signals·teams·links 주소 */
export function slimPaths(slim) {
  return Object.fromEntries(SLIM_TABLES.map(t => [t, slim ? `lab/data/app/${t}_core.csv` : `lab/data/${t}.csv`]));
}

/**
 * 이 화면을 그리기 전에 rest 를 받아야 하나.
 * rest 는 '기준일 = data_end, 신인 N년' 일 때 홈·발굴·차트 숫자에 안 닿는 줄이라, 과거 기준일·더 긴 신인 기준이면 필요하다.
 * @param {string} route
 * @param {{asOf?: string, dataEnd?: string, newcomerYears?: number, slimNewcomerYears?: number}} ctx
 */
export function needsFullData(route, { asOf = '', dataEnd = '', newcomerYears = 0, slimNewcomerYears = 0 } = {}) {
  if (!CORE_SAFE_ROUTES.has(route)) return true;
  if (asOf && dataEnd && asOf !== dataEnd) return true;
  return Number(newcomerYears) > Number(slimNewcomerYears);
}
