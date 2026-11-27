# Research cache

Короткие проверенные заметки, чтобы не повторять исследования. Устаревшее
помечать, а не удалять.

## UI audit tools (2026-11)

- **Impeccable** (`npx impeccable detect <url>`), Apache-2.0. Детерминированные
  правила, работает с запущенным приложением через Chrome/Edge. Полезен для
  мелкого текста, контраста, slop-паттернов.
  Ограничение: Streamlit DOM меняется между версиями; селекторы проверять.
- **axe-core** 4.10 через Playwright, MPL-2.0. Ловит WCAG: alt, контраст,
  ARIA. Streamlit `st.image` поддерживает `alt=` с версии 1.67 — использовать.
- **Playwright Python** с системным Brave: `executable_path=...`, без установки
  браузера. Скриншоты и axe.

Результат итерации 10: Impeccable 31 → 0 на обзоре; axe critical
`image-alt` (2) и serious `color-contrast` (1) устранены. Остаётся minor
`presentation-role-conflict` внутри Streamlit.

## Streamlit specifics

- Навигация `st.segmented_control` в 1.67 рендерится как
  `[data-testid="stButtonGroup"]` с `button[role="radio"]`; старый
  `stSegmentedControl` не существует.
- `st.image(..., alt="...")` поддерживается; без alt axe даёт critical.
- `st.dataframe` рисуется canvas и не попадает в текстовый DOM/скриншоты
  headless; для коротких таблиц использовать `st.table`.
- CSS внутри f-string требует `{{ }}`.

## ML / deployment failures

- FasterRCNN-MobileNetV3 ONNX export падает на Reshape в roi_heads
  (torch 2.9.1 / ORT 1.32). RetinaNet экспортируется.
- DPT-Large ONNX ~1.3 ГБ; не включать в пользовательский ZIP.
- GPU: onnxruntime-gpu требует `ort.preload_dlls()` на Windows.
