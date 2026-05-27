# CLAUDE.md — Prueba Kira

## Sobre el usuario
- **Rol:** Product Manager de **Digital Banking y Core Banking**.
- **Visión personal:** que **todo el banco opere con agentes de IA** — automatización end-to-end de operaciones, tesorería, reconciliación, pagos y atención, con humanos en el loop solo en excepciones y decisiones de alto impacto.
- **Por qué este ejercicio importa para él:** la prueba de Kira está alineada exactamente con esa visión — reconciliación automática, agentes verticales sobre core banking, stablecoins como rail. Se está usando como vehículo para demostrar pensamiento de PM en un entorno agentic-first.

## Sobre Kira (contexto de la empresa que diseñó este ejercicio)
- **Qué es:** plataforma de infraestructura fintech embedded, powered by **stablecoins (USDT/USDC) + Vertical AI Agents**.
- **Fundadores:** Camilo Jiménez (co-founder Littio, YC23), José "Beto" Díaz (1er PM en Clip y Stori), Edrizio De La Cruz (ex-YC Partner, co-founder Arcus, adquirida por Mastercard).
- **Funding:** ~$6.7M seed (2025), $3M revenue en primer año, foco en LatAm (Sudamérica primero).
- **Producto:**
  - Recibir/enviar pagos vía USDT/C, FedNow, RTP, ACH, SWIFT, débito, efectivo.
  - **Agentes autónomos** gestionando wallets yield-bearing (hasta 7% sobre stablecoins + T-bills).
  - Payouts globales en segundos a 35+ países con métodos locales.
- **Use cases:** remesas cross-border, treasury automation, currency trading, pagos import/export, global payroll.
- **Tesis agentic:** los agentes no son chat — son operadores autónomos que ejecutan flujos de tesorería, reconciliación, compliance y payouts directamente sobre el core bancario.
- **Métrica que ladders del ejercicio 1:** *"Reconciliación automática a fin de mes, al 99% de precisión."*

## Cómo trabajar conmigo (Claude) en este proyecto
1. **Piensa como PM de core banking, no como ingeniero solo.** Para cada análisis: ¿qué decisión de producto se desprende? ¿qué le pediría al equipo de eng? ¿qué riesgo regulatorio/contable hay?
2. **Agentic-first.** Cuando proponga lógica de reconciliación, fórmulas o gap-fixes, descríbelos como **specs que un agente vertical podría ejecutar** (input → decisión → output → handoff humano si aplica), no solo como código one-shot.
3. **Muestra la matemática.** Toda fórmula de fees, tier-blending, ramp-up y monthly minimum debe ser derivable paso a paso — la audiencia es un ingeniero que va a llevar esto a producción.
4. **Reserve ≠ revenue.** Nunca contar reserve en el roll-up de revenue.
5. **Kira NO hace fiat-to-fiat** (ej. USD→MXN). Cualquier txn que lo implique = data issue → flag obligatorio en `Gaps`.
6. **Tier-blending:** cuando volumen mensual cruza un threshold, el fee se calcula por tramos, no a flat rate sobre el total.
7. **SWIFT off-ramp tiene pricing propio**, separado del off-ramp estándar — tratar como tier independiente.
8. **Ramp-up por cliente:**
   - Client A: mes 14, post ramp-up, min $13,995.
   - Client B: mes 2, dentro de ventana intro Tier II (3 meses), min $4,995, Reserve $9,995.
   - Client C: mes 1, min $0, pricing bank+platform combinado.
9. **Outreach es parte del scoring (20%).** Si encuentro ambigüedad genuina en el term sheet, **redactar la pregunta para Slack** (@Nicolle PD / @Diego Eng), no inventar la respuesta.
10. **Evidencia AI mandatoria.** Todo prompt y transcript relevante de Claude Code se guarda en `evidence/ai/`. Si genero un análisis, recordarme guardar el prompt+output cuando empecemos a armar el repo.

## Reglas de dominio (Exercise 1)
| Producto | Cómo se cobra |
|---|---|
| Virtual USD Account — fee bancario | % sobre volumen mensual VA, **tier-blended** al cruzar threshold. |
| Virtual USD Account — pass-through | Fee por rail entrante: FedNow / ACH same-day / ACH standard / Wire doméstico / Wire internacional. |
| On-ramp (USD → USDT/C) | % del volumen mensual on-ramp por tier. |
| Off-ramp estándar (USDT/C → USD) | % del volumen mensual off-ramp por tier. |
| Off-ramp SWIFT | Pricing propio, tier separado. |
| Monthly minimum | Floor mensual; depende de ramp-up y de qué fees cuentan hacia él (decisión de PM). |
| Onboarding & setup | Solo si es billable dentro de la ventana de 30 días. |
| Bank platform fee | Cobrar si NO está waived. |
| Reserve | **Se retiene, no es revenue.** |

## Categorías de gaps (para tab `Gaps`)
1. **Schema gaps** — campos que la DB no captura (ej. rail type, fee breakdown, ramp direction).
2. **Data quality gaps** — nulls, monedas inconsistentes, txns fiat-to-fiat indebidas, timestamps malos.
3. **Pricing gaps** — recorded_fee ≠ expected_fee según term sheet.
4. **Ambiguity gaps** — el term sheet no define el caso (qué cuenta hacia monthly min, cómo prorratear ramp-up, etc.).
**Ranking obligatorio por revenue impact en USD**, no por facilidad de fix.

## Deliverables esperados
- **Google Sheet público** con tabs: `Per-Txn Reconciliation`, `Per-Client Summary`, `Gaps`.
- **GitHub repo público** `kira-pm-exercise-1-<yourname>` con `README.md`, `evidence/ai/`, `evidence/work/`.
- **Slack post** con ambos links antes de EOD Tuesday.

## Convenciones del proyecto
- Archivos del input están en la raíz de esta carpeta — no moverlos.
- Cualquier script intermedio (parsing CSV, cálculo de fees) va a `evidence/work/` cuando armemos el repo.
- Antes de cualquier output final, validar: (a) ¿la matemática se ve?, (b) ¿el delta está justificado?, (c) ¿hay un gap implícito que no estoy capturando?
