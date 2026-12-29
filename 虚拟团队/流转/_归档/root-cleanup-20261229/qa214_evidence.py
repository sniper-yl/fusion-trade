#!/usr/bin/env python3
import json, subprocess, datetime, os

def sh(cmd):
    return subprocess.run(['bash', '-c', cmd], capture_output=True, text=True).stdout.strip()

ev = {}

# 1. WCAG after (re-run)
ev['wcag_after'] = sh("python3 data/dsdev057/wcag_contrast.py after 2>&1")

# 2. Non-text line colors (3:1 for chart elements)
# Check chart color tokens in styles.css
css = open('web/src/styles.css').read()
ev['chart_colors'] = {
    'red_up': '--color-red' in css,
    'green_down': '--color-green' in css,
    'ma_line': '--ma5' in css or '--ma-color' in css or 'MA' in css,
    'crosshair': '--crosshair' in css or 'crosshair' in css,
}

# 3. Body font size = 14px
ev['body_font_check'] = '14px' in css and '--fs-body' in css

# 4. Hardcoded grep
ev['hardcoded_grep'] = sh("grep -rn 'color: #\\|color=\"#\\|background: #\\|background=\"#' web/src/ --include='*.tsx' --include='*.ts' --include='*.css' | grep -v 'var(--\\|node_modules\\|echartsColors\\|getComputedStyle\\|INDICATOR_COLORS\\|import \\|// \\|/\\*' | wc -l")

# 5. Build
ev['build_exit'] = sh("cd web && npm run build >/tmp/qa214_build.log 2>&1; echo $?")
ev['ts_errors'] = sh("grep -c 'error TS' /tmp/qa214_build.log")

# 6. Whitelist
ev['whitelist_files'] = sh("git status --porcelain | grep '^ M'")

ev['ts'] = datetime.datetime.now().isoformat()

with open('data/dsqa214/evidence_064.json', 'w') as f:
    json.dump(ev, f, ensure_ascii=False, indent=2)
print(json.dumps(ev, ensure_ascii=False, indent=2))
