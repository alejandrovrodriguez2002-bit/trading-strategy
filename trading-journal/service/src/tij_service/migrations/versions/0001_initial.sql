-- Trading Intelligence Journal: esquema inicial (SQLite >= 3.45, cifrado con SQLCipher)
-- Convenciones:
--   * Importes, precios y volúmenes: TEXT con decimal canónico ("1.05"). Python los lee como Decimal, nunca como float.
--   * Fechas: TEXT ISO-8601 en UTC terminado en "Z". La zona horaria solo se aplica al mostrar.
--   * NULL significa "el dato no existe". Nunca se rellena con 0 ni con una estimación silenciosa.
--   * Las tablas marcadas [INMUTABLE] rechazan UPDATE mediante triggers.

-- ============ 1. CUENTAS E INSTRUMENTOS ============
CREATE TABLE accounts (
  id INTEGER PRIMARY KEY,
  broker TEXT NOT NULL,                       -- 'capital_com', 'manual', ...
  external_id TEXT NOT NULL,
  environment TEXT NOT NULL CHECK (environment IN ('live','demo')),
  name TEXT,
  currency TEXT NOT NULL,
  credential_ref TEXT,                        -- nombre de la entrada en Windows Credential Manager; jamás el secreto
  created_at TEXT NOT NULL,
  UNIQUE (broker, environment, external_id)
);

CREATE TABLE instruments (
  id INTEGER PRIMARY KEY,
  broker TEXT NOT NULL,
  epic TEXT NOT NULL,
  name TEXT, type TEXT, quote_currency TEXT, lot_size TEXT,
  details_json TEXT CHECK (details_json IS NULL OR json_valid(details_json)),
  fetched_at TEXT,
  UNIQUE (broker, epic)
);

-- ============ 2. CAPA ORIGINAL DEL BROKER ============
CREATE TABLE sync_runs (
  id INTEGER PRIMARY KEY,
  account_id INTEGER NOT NULL REFERENCES accounts(id),
  started_at TEXT NOT NULL, finished_at TEXT,
  status TEXT NOT NULL CHECK (status IN ('running','ok','partial','failed')),
  requests INTEGER NOT NULL DEFAULT 0, new_records INTEGER NOT NULL DEFAULT 0,
  error_code TEXT                             -- código sin datos sensibles
);

CREATE TABLE sync_windows (                   -- qué intervalos están completos; un hueco es visible, no silencioso
  account_id INTEGER NOT NULL REFERENCES accounts(id),
  resource TEXT NOT NULL CHECK (resource IN ('activity','transactions')),
  window_start TEXT NOT NULL, window_end TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('complete','failed','unavailable')),
  sync_run_id INTEGER NOT NULL REFERENCES sync_runs(id),
  PRIMARY KEY (account_id, resource, window_start, window_end),
  CHECK (window_end > window_start)
);

CREATE TABLE broker_records (                 -- [INMUTABLE] JSON tal como llegó
  id INTEGER PRIMARY KEY,
  account_id INTEGER NOT NULL REFERENCES accounts(id),
  sync_run_id INTEGER NOT NULL REFERENCES sync_runs(id),
  resource TEXT NOT NULL CHECK (resource IN ('activity','transaction','position','working_order','account','manual_import')),
  payload_json TEXT NOT NULL CHECK (json_valid(payload_json)),
  payload_sha256 TEXT NOT NULL,
  occurrence INTEGER NOT NULL DEFAULT 1,      -- distingue dos registros idénticos dentro de una misma respuesta
  received_at TEXT NOT NULL,
  UNIQUE (account_id, resource, payload_sha256, occurrence)
);

-- ============ 3. CAPA NORMALIZADA (reconstruible desde broker_records) ============
CREATE TABLE orders (
  id INTEGER PRIMARY KEY,
  account_id INTEGER NOT NULL REFERENCES accounts(id),
  instrument_id INTEGER NOT NULL REFERENCES instruments(id),
  external_id TEXT NOT NULL,
  direction TEXT CHECK (direction IN ('BUY','SELL')),
  order_type TEXT, status TEXT NOT NULL,
  size TEXT, level TEXT, stop_level TEXT, profit_level TEXT,
  created_at TEXT, updated_at TEXT,
  broker_record_id INTEGER NOT NULL REFERENCES broker_records(id),
  UNIQUE (account_id, external_id)
);

CREATE TABLE executions (
  id INTEGER PRIMARY KEY,
  account_id INTEGER NOT NULL REFERENCES accounts(id),
  instrument_id INTEGER NOT NULL REFERENCES instruments(id),
  order_id INTEGER REFERENCES orders(id),
  external_key TEXT NOT NULL,                 -- clave determinista del adaptador
  external_deal_id TEXT,
  effect TEXT NOT NULL CHECK (effect IN ('open','increase','reduce','close','unknown')),
  direction TEXT CHECK (direction IN ('BUY','SELL')),
  size TEXT, price TEXT,
  close_source TEXT,                          -- USER, SL, TP, CLOSE_OUT, ... según el broker
  executed_at TEXT NOT NULL,
  broker_record_id INTEGER NOT NULL REFERENCES broker_records(id),
  UNIQUE (account_id, external_key)
);

CREATE TABLE cash_movements (                 -- P&L, swaps, comisiones, depósitos
  id INTEGER PRIMARY KEY,
  account_id INTEGER NOT NULL REFERENCES accounts(id),
  external_key TEXT NOT NULL,
  external_deal_id TEXT,
  kind TEXT NOT NULL CHECK (kind IN ('trade_pnl','commission','swap','fx_commission','correction','deposit','withdrawal','other')),
  broker_type TEXT NOT NULL,                  -- valor original: TRADE, SWAP, TRADE_COMMISSION...
  amount TEXT NOT NULL, currency TEXT NOT NULL,
  occurred_at TEXT NOT NULL,
  broker_record_id INTEGER NOT NULL REFERENCES broker_records(id),
  UNIQUE (account_id, external_key)
);

CREATE TABLE protection_snapshots (           -- stop y objetivo observados mientras la posición estuvo abierta
  id INTEGER PRIMARY KEY,
  account_id INTEGER NOT NULL REFERENCES accounts(id),
  external_deal_id TEXT NOT NULL,
  stop_level TEXT, profit_level TEXT, observed_at TEXT NOT NULL,
  broker_record_id INTEGER NOT NULL REFERENCES broker_records(id),
  UNIQUE (account_id, external_deal_id, observed_at)
);

-- ============ 4. OPERACIONES (EXPEDIENTE) ============
CREATE TABLE trades (
  id INTEGER PRIMARY KEY,
  account_id INTEGER NOT NULL REFERENCES accounts(id),
  instrument_id INTEGER NOT NULL REFERENCES instruments(id),
  grouping_key TEXT NOT NULL,                 -- estable entre sincronizaciones: conserva notas y capturas
  grouping_version INTEGER NOT NULL,
  grouping_locked INTEGER NOT NULL DEFAULT 0 CHECK (grouping_locked IN (0,1)),
  direction TEXT NOT NULL CHECK (direction IN ('long','short')),
  status TEXT NOT NULL CHECK (status IN ('open','closed')),
  opened_at TEXT, closed_at TEXT,
  max_size TEXT, avg_entry_price TEXT, avg_exit_price TEXT,
  gross_pnl TEXT, commission TEXT, swap TEXT, net_pnl TEXT, pnl_currency TEXT,
  completeness TEXT NOT NULL CHECK (completeness IN ('complete','incomplete','unreconciled')),
  missing_fields_json TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(missing_fields_json)),
  updated_at TEXT NOT NULL,
  UNIQUE (account_id, grouping_key),
  CHECK (closed_at IS NULL OR opened_at IS NULL OR closed_at >= opened_at),
  CHECK (status = 'closed' OR closed_at IS NULL),
  CHECK (completeness <> 'complete' OR missing_fields_json = '[]')
);
CREATE INDEX trades_filter ON trades (account_id, status, closed_at, instrument_id, direction);

CREATE TABLE trade_executions (
  trade_id INTEGER NOT NULL REFERENCES trades(id) ON DELETE CASCADE,
  execution_id INTEGER NOT NULL REFERENCES executions(id),
  size TEXT NOT NULL,                         -- una ejecución que invierte la posición se reparte entre dos trades
  PRIMARY KEY (trade_id, execution_id)
);
CREATE TABLE trade_cash_movements (
  trade_id INTEGER NOT NULL REFERENCES trades(id) ON DELETE CASCADE,
  cash_movement_id INTEGER NOT NULL UNIQUE REFERENCES cash_movements(id),  -- un importe jamás cuenta dos veces
  PRIMARY KEY (trade_id, cash_movement_id)
);

CREATE TABLE trade_journal (                  -- lo que aporta el trader; la sincronización no toca esta tabla
  trade_id INTEGER PRIMARY KEY REFERENCES trades(id),
  timeframe TEXT, session_override TEXT, context TEXT,
  planned_stop TEXT, planned_target TEXT, planned_risk TEXT,
  risk_source TEXT CHECK (risk_source IN ('trader','broker_snapshot')),
  rating INTEGER CHECK (rating BETWEEN 1 AND 5),
  followed_plan INTEGER CHECK (followed_plan IN (0,1)),
  updated_at TEXT NOT NULL,
  CHECK (planned_risk IS NULL OR risk_source IS NOT NULL)
);
CREATE TABLE trade_notes (
  id INTEGER PRIMARY KEY, trade_id INTEGER REFERENCES trades(id),
  body TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE tags (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL COLLATE NOCASE,
  kind TEXT NOT NULL CHECK (kind IN ('setup','mistake','context','custom')),
  UNIQUE (kind, name)
);
CREATE TABLE trade_tags (
  trade_id INTEGER NOT NULL REFERENCES trades(id), tag_id INTEGER NOT NULL REFERENCES tags(id),
  PRIMARY KEY (trade_id, tag_id)
);

-- ============ 5. CAPTURAS, AUDIO Y TRANSCRIPCIONES ============
CREATE TABLE media (                          -- [INMUTABLE] salvo deleted_at
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('screenshot','audio')),
  relative_path TEXT NOT NULL UNIQUE,         -- archivo cifrado dentro de la bóveda
  sha256 TEXT NOT NULL,                       -- del contenido original
  bytes INTEGER NOT NULL, mime TEXT NOT NULL,
  captured_at TEXT NOT NULL,
  capture_mode TEXT CHECK (capture_mode IN ('monitor','region','voice')),
  hotkey_action TEXT, width INTEGER, height INTEGER, duration_ms INTEGER,
  deleted_at TEXT
);
CREATE TABLE trade_media (                    -- sin fila = bandeja "sin asignar"
  media_id INTEGER NOT NULL REFERENCES media(id), trade_id INTEGER NOT NULL REFERENCES trades(id),
  stage TEXT CHECK (stage IN ('before','entry','during','exit','after')),
  link_source TEXT NOT NULL CHECK (link_source IN ('auto','trader')),
  link_reason TEXT, created_at TEXT NOT NULL,
  PRIMARY KEY (media_id, trade_id)
);
CREATE TABLE transcripts (                    -- [INMUTABLE] una fila por ejecución del motor
  id INTEGER PRIMARY KEY, media_id INTEGER NOT NULL REFERENCES media(id),
  engine TEXT NOT NULL, engine_version TEXT NOT NULL, language TEXT NOT NULL,
  full_text TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE transcript_segments (            -- [INMUTABLE]
  id INTEGER PRIMARY KEY, transcript_id INTEGER NOT NULL REFERENCES transcripts(id),
  position INTEGER NOT NULL, start_ms INTEGER, end_ms INTEGER, text TEXT NOT NULL,
  UNIQUE (transcript_id, position)
);
CREATE TABLE transcript_corrections (         -- la corrección vive aparte; el original no cambia
  id INTEGER PRIMARY KEY, segment_id INTEGER NOT NULL REFERENCES transcript_segments(id),
  corrected_text TEXT NOT NULL, created_at TEXT NOT NULL
);

-- ============ 6. PRIVACIDAD E IA ============
CREATE TABLE consents (
  id INTEGER PRIMARY KEY,
  provider TEXT NOT NULL,
  data_kind TEXT NOT NULL CHECK (data_kind IN ('audio','screenshot','transcript','trade_data')),
  scope TEXT NOT NULL CHECK (scope IN ('once','until_revoked')),
  media_id INTEGER REFERENCES media(id),
  granted_at TEXT NOT NULL, revoked_at TEXT,
  CHECK (scope = 'until_revoked' OR data_kind NOT IN ('audio','screenshot') OR media_id IS NOT NULL)
);
CREATE TABLE ai_runs (
  id INTEGER PRIMARY KEY,
  trade_id INTEGER REFERENCES trades(id),
  purpose TEXT NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL, prompt_version TEXT NOT NULL,
  is_external INTEGER NOT NULL CHECK (is_external IN (0,1)),
  input_manifest_json TEXT NOT NULL CHECK (json_valid(input_manifest_json)),  -- qué salió del equipo, con hashes
  output_json TEXT CHECK (output_json IS NULL OR json_valid(output_json)),
  status TEXT NOT NULL CHECK (status IN ('ok','failed','refused')),
  input_tokens INTEGER, output_tokens INTEGER, created_at TEXT NOT NULL
);
CREATE TABLE ai_run_consents (
  ai_run_id INTEGER NOT NULL REFERENCES ai_runs(id), consent_id INTEGER NOT NULL REFERENCES consents(id),
  PRIMARY KEY (ai_run_id, consent_id)
);
CREATE TABLE claims (                         -- [INMUTABLE] cada conclusión, separada por naturaleza
  id INTEGER PRIMARY KEY,
  ai_run_id INTEGER NOT NULL REFERENCES ai_runs(id),
  trade_id INTEGER REFERENCES trades(id),
  kind TEXT NOT NULL CHECK (kind IN ('observed_fact','trader_statement','ai_inference')),
  category TEXT NOT NULL CHECK (category IN ('entry_thesis','market_context','liquidity','absorption','cvd','poc','fvg',
    'supply_demand','risk_management','emotion','intention','mistake','improvement','other')),
  body TEXT NOT NULL,
  primary_evidence_id INTEGER NOT NULL REFERENCES claim_evidence(id) DEFERRABLE INITIALLY DEFERRED,
  created_at TEXT NOT NULL,
  -- La IA no puede inferir emociones ni intenciones: solo registrar las que el trader declaró.
  CHECK (category NOT IN ('emotion','intention') OR kind = 'trader_statement')
);
CREATE TABLE claim_evidence (
  id INTEGER PRIMARY KEY,
  claim_id INTEGER NOT NULL REFERENCES claims(id) DEFERRABLE INITIALLY DEFERRED,
  segment_id INTEGER REFERENCES transcript_segments(id),
  note_id INTEGER REFERENCES trade_notes(id),
  media_id INTEGER REFERENCES media(id),
  broker_record_id INTEGER REFERENCES broker_records(id),
  metric_key TEXT,
  quote TEXT,
  CHECK ((segment_id IS NOT NULL) + (note_id IS NOT NULL) + (media_id IS NOT NULL)
       + (broker_record_id IS NOT NULL) + (metric_key IS NOT NULL) = 1)
);
CREATE TABLE claim_reviews (                  -- corrección manual, sin sobrescribir la salida de la IA
  id INTEGER PRIMARY KEY, claim_id INTEGER NOT NULL REFERENCES claims(id),
  decision TEXT NOT NULL CHECK (decision IN ('accepted','rejected','corrected')),
  corrected_body TEXT, created_at TEXT NOT NULL,
  CHECK (decision <> 'corrected' OR corrected_body IS NOT NULL)
);

-- ============ 7. PRECIOS Y EXCURSIONES ============
CREATE TABLE price_bars (
  instrument_id INTEGER NOT NULL REFERENCES instruments(id),
  source TEXT NOT NULL, resolution TEXT NOT NULL, start_at TEXT NOT NULL,
  open_bid TEXT, high_bid TEXT, low_bid TEXT, close_bid TEXT,
  open_ask TEXT, high_ask TEXT, low_ask TEXT, close_ask TEXT, volume TEXT,
  PRIMARY KEY (instrument_id, source, resolution, start_at)
) WITHOUT ROWID;
CREATE TABLE trade_excursions (               -- intervalo, porque la vela de entrada y la de salida son ambiguas
  trade_id INTEGER NOT NULL REFERENCES trades(id) ON DELETE CASCADE,
  algorithm_version INTEGER NOT NULL, source TEXT NOT NULL, resolution TEXT NOT NULL,
  mae_low TEXT, mae_high TEXT, mfe_low TEXT, mfe_high TEXT,
  coverage REAL NOT NULL CHECK (coverage BETWEEN 0 AND 1),
  PRIMARY KEY (trade_id, algorithm_version, source, resolution)
);

-- ============ 8. BÚSQUEDA, CONFIGURACIÓN Y COPIAS ============
CREATE TABLE search_documents (               -- regenerable; los vectores van en una tabla virtual sqlite-vec
  id INTEGER PRIMARY KEY, trade_id INTEGER REFERENCES trades(id),
  source_table TEXT NOT NULL, source_id INTEGER NOT NULL,
  body TEXT NOT NULL, embedding_model TEXT,
  UNIQUE (source_table, source_id)
);
CREATE VIRTUAL TABLE search_fts USING fts5(body, content='search_documents', content_rowid='id', tokenize='unicode61 remove_diacritics 2');
CREATE TRIGGER sd_ai AFTER INSERT ON search_documents BEGIN INSERT INTO search_fts(rowid, body) VALUES (new.id, new.body); END;
CREATE TRIGGER sd_ad AFTER DELETE ON search_documents BEGIN INSERT INTO search_fts(search_fts, rowid, body) VALUES ('delete', old.id, old.body); END;
CREATE TRIGGER sd_au AFTER UPDATE ON search_documents BEGIN
  INSERT INTO search_fts(search_fts, rowid, body) VALUES ('delete', old.id, old.body);
  INSERT INTO search_fts(rowid, body) VALUES (new.id, new.body); END;

CREATE TABLE settings (key TEXT PRIMARY KEY, value_json TEXT NOT NULL CHECK (json_valid(value_json)), updated_at TEXT NOT NULL);
CREATE TABLE backups (
  id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, destination TEXT NOT NULL,
  sha256 TEXT NOT NULL, verified_at TEXT      -- solo se llena tras restaurarla en una copia temporal
);

-- ============ 9. TRIGGERS DE INMUTABILIDAD Y EVIDENCIA ============
CREATE TRIGGER broker_records_ro BEFORE UPDATE ON broker_records BEGIN SELECT RAISE(ABORT,'broker_records es inmutable'); END;
CREATE TRIGGER broker_records_nd BEFORE DELETE ON broker_records BEGIN SELECT RAISE(ABORT,'broker_records es inmutable'); END;
CREATE TRIGGER transcripts_ro BEFORE UPDATE ON transcripts BEGIN SELECT RAISE(ABORT,'transcripts es inmutable'); END;
CREATE TRIGGER segments_ro BEFORE UPDATE ON transcript_segments BEGIN SELECT RAISE(ABORT,'transcript_segments es inmutable'); END;
CREATE TRIGGER claims_ro BEFORE UPDATE ON claims BEGIN SELECT RAISE(ABORT,'claims es inmutable'); END;
CREATE TRIGGER evidence_ro BEFORE UPDATE ON claim_evidence BEGIN SELECT RAISE(ABORT,'claim_evidence es inmutable'); END;
CREATE TRIGGER media_ro BEFORE UPDATE OF kind, relative_path, sha256, bytes, mime, captured_at ON media
  BEGIN SELECT RAISE(ABORT,'el original de media es inmutable'); END;
-- Una declaración del trader solo puede apoyarse en su voz o en sus notas.
CREATE TRIGGER statement_evidence BEFORE INSERT ON claim_evidence
  WHEN (SELECT kind FROM claims WHERE id = new.claim_id) = 'trader_statement' AND new.segment_id IS NULL AND new.note_id IS NULL
  BEGIN SELECT RAISE(ABORT,'una declaración requiere transcripción o nota'); END;
CREATE TRIGGER evidence_matches_claim BEFORE INSERT ON claim_evidence
  WHEN NOT EXISTS (SELECT 1 FROM claims WHERE id = new.claim_id)
  BEGIN SELECT RAISE(ABORT,'inserta primero la conclusión y después su evidencia'); END;
