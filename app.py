from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
import os
import json
from datetime import datetime
from functools import wraps

app = Flask(__name__)
app.secret_key = 'tpk_super_secret_key_2026'

# ─────────────────────────────────────────
# 로그인 계정 설정 (ID / 비밀번호)
# ─────────────────────────────────────────
USERS = {
    'tpk':   'asahi2026',   # 일반 사용자
    'admin': 'admin2026',   # 관리자
}

# ─────────────────────────────────────────
# 로그인 필수 데코레이터
# ─────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login', next=request.url))
        return f(*args, **kwargs)
    return decorated

# ─────────────────────────────────────────
# 모든 HTML 응답에 폰트 자동 주입
# ─────────────────────────────────────────
FONT_INJECT = '''<link href="https://fonts.googleapis.com/css2?family=Noto+Serif+KR:wght@400;600;700&display=swap" rel="stylesheet">
<style>
@font-face {
  font-family: 'Noto Serif KR';
  font-weight: 400;
  src: url('/static/fonts/NotoSerifKR-Regular.ttf') format('truetype');
  font-display: swap;
}
@font-face {
  font-family: 'Noto Serif KR';
  font-weight: 600;
  src: url('/static/fonts/NotoSerifKR-SemiBold.ttf') format('truetype');
  font-display: swap;
}
@font-face {
  font-family: 'Noto Serif KR';
  font-weight: 700;
  src: url('/static/fonts/NotoSerifKR-Bold.ttf') format('truetype');
  font-display: swap;
}
html, body, * {
  font-family: 'Noto Serif KR', serif !important;
}
</style>'''

@app.after_request
def inject_font(response):
    if response.content_type and 'text/html' in response.content_type:
        body = response.get_data(as_text=True)
        if '<head>' in body:
            body = body.replace('<head>', '<head>' + FONT_INJECT, 1)
        elif '<HEAD>' in body:
            body = body.replace('<HEAD>', '<HEAD>' + FONT_INJECT, 1)
        response.set_data(body)
    return response

# ─────────────────────────────────────────
# 설정 파일
# ─────────────────────────────────────────
CONFIG_FILE = 'system_config.json'
DEFAULT_CONFIG = {
    "menu_items": [],
    "pdf_paths": {},
    "custom_menus": [],
    "menu_labels": {
        "data_input":     "현장 데이터 입력",
        "data_manage":    "데이터 분석 및 관리",
        "admin_settings": "관리자 환경설정",
        "qr_code":        "공정별 QR코드",
        "logout":         "로그아웃",
        "history":        "이력 조회"
    }
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            try:
                cfg = json.load(f)
                cfg.setdefault('menu_items', [])
                cfg.setdefault('pdf_paths', {})
                cfg.setdefault('custom_menus', [])
                cfg.setdefault('menu_labels', DEFAULT_CONFIG['menu_labels'])
                return cfg
            except Exception:
                pass
    return dict(DEFAULT_CONFIG)

def save_config(cfg):
    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

# ─────────────────────────────────────────
# 로그인 / 로그아웃
# ─────────────────────────────────────────
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        if USERS.get(username) == password:
            session['logged_in'] = True
            session['username']  = username
            return redirect(url_for('index'))
        flash('아이디 또는 비밀번호가 올바르지 않습니다.')
    return render_template('login.html', next=request.args.get('next', ''))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ─────────────────────────────────────────
# 메인 대시보드
# ─────────────────────────────────────────
@app.route('/')
@login_required
def index():
    cfg = load_config()
    logs   = [i for i in cfg['menu_items'] if i.get('category') == 'log']
    sheets = [i for i in cfg['menu_items'] if i.get('category') == 'sheet']
    ml = cfg.get('menu_labels', DEFAULT_CONFIG['menu_labels'])
    custom_menus = cfg.get('custom_menus', [])
    return render_template('main.html', logs=logs, sheets=sheets, ml=ml, custom_menus=custom_menus)

# ─────────────────────────────────────────
# 일지 페이지 렌더링
# ─────────────────────────────────────────
@app.route('/log/<int:log_id>')
@login_required
def show_log(log_id):
    cfg  = load_config()
    item = next((i for i in cfg['menu_items'] if i.get('id') == log_id), None)
    if item is None:
        return "해당 일지를 찾을 수 없습니다.", 404
    target_html = item.get('template_file', 'coating.html')
    section     = request.args.get('section', '')
    return render_template(target_html, log_title=item.get('title', ''), section=section)

# ─────────────────────────────────────────
# 폴더 탐색기 API
# ─────────────────────────────────────────
@app.route('/api/browse_folder')
@login_required
def browse_folder():
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        folder_path = filedialog.askdirectory(title="폴더를 선택하세요")
        root.destroy()
        return jsonify({"path": folder_path})
    except Exception as e:
        return jsonify({"path": "", "error": str(e)})

# ─────────────────────────────────────────
# 운전상태 체크표 저장 API
# ─────────────────────────────────────────
@app.route('/api/save_operation_check', methods=['POST'])
@login_required
def save_operation_check():
    try:
        payload    = request.get_json(force=True)
        line       = payload.get('line', '')
        shift      = payload.get('shift', '')
        writer     = payload.get('writer', '')
        check_date = payload.get('date', '')
        lot_no     = payload.get('lot_no', '')
        item_name  = payload.get('item_name', '')
        saved_at   = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        cfg = load_config()
        op_item = next((i for i in cfg['menu_items']
                        if 'coating' in i.get('template_file', '')
                        or 'operation' in i.get('template_file', '')), None)
        item_id_str = str(op_item['id']) if op_item else '0'
        line_paths  = cfg['pdf_paths'].get(item_id_str, {})
        pdf_path    = line_paths.get(str(line), '')

        if not pdf_path:
            return jsonify({"status": "error",
                            "message": f"TPK-{line} 라인의 PDF 저장 경로가 설정되지 않았습니다.\n관리자 설정에서 경로를 지정해주세요."}), 400
        if not os.path.isdir(pdf_path):
            return jsonify({"status": "error",
                            "message": f"설정된 경로가 존재하지 않습니다: {pdf_path}"}), 400

        dt           = datetime.strptime(check_date, '%Y-%m-%d') if check_date else datetime.now()
        month_folder = os.path.normpath(os.path.join(pdf_path, f"{dt.month}월"))
        os.makedirs(month_folder, exist_ok=True)

        pdf_filename  = f"{dt.strftime('%Y.%m.%d')}.{shift}직.pdf"
        json_filename = f"{dt.strftime('%Y.%m.%d')}.{shift}직.json"
        full_path     = os.path.normpath(os.path.join(month_folder, pdf_filename))
        json_path     = os.path.normpath(os.path.join(month_folder, json_filename))

        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import ParagraphStyle
            from reportlab.lib.units import mm
            from reportlab.lib import colors
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
        except ImportError:
            return jsonify({"status": "error",
                            "message": "pip install reportlab 을 실행한 후 재시작하세요."}), 500

        try:
            font_path      = r'C:\Windows\Fonts\malgun.ttf'
            font_bold_path = r'C:\Windows\Fonts\malgunbd.ttf'
            try:
                pdfmetrics.registerFont(TTFont('Korean',     font_path))
                pdfmetrics.registerFont(TTFont('KoreanBold', font_bold_path))
            except Exception:
                pass

            if os.path.exists(full_path):
                try: os.remove(full_path)
                except Exception: pass

            doc = SimpleDocTemplate(full_path, pagesize=A4,
                                    leftMargin=15*mm, rightMargin=15*mm,
                                    topMargin=15*mm, bottomMargin=15*mm)

            sTitle  = ParagraphStyle('t', fontName='KoreanBold', fontSize=14, alignment=1, spaceAfter=6)
            sSub    = ParagraphStyle('s', fontName='Korean',     fontSize=9,  alignment=1, spaceAfter=10,
                                     textColor=colors.HexColor('#555555'))
            sNormal = ParagraphStyle('n', fontName='Korean',     fontSize=9)
            sBold   = ParagraphStyle('b', fontName='KoreanBold', fontSize=9)

            story = []
            story.append(Paragraph(f'TPK-{line} 도공라인 운전 상태 체크표', sTitle))
            story.append(Paragraph(f'저장일시: {saved_at}', sSub))

            meta_data = [
                ['도공막 종목', item_name or '—', '도공막 LOT', lot_no or '—'],
                ['체크일자',    check_date or '—', '직 / 작성자', f'{shift}직 / {writer or "—"}'],
            ]
            mt = Table(meta_data, colWidths=[30*mm, 60*mm, 30*mm, 60*mm])
            mt.setStyle(TableStyle([
                ('FONTNAME',   (0,0), (-1,-1), 'Korean'),
                ('FONTNAME',   (0,0), (0,-1),  'KoreanBold'),
                ('FONTNAME',   (2,0), (2,-1),  'KoreanBold'),
                ('FONTSIZE',   (0,0), (-1,-1), 9),
                ('BACKGROUND', (0,0), (0,-1),  colors.HexColor('#f0f0f0')),
                ('BACKGROUND', (2,0), (2,-1),  colors.HexColor('#f0f0f0')),
                ('GRID',       (0,0), (-1,-1), 0.5, colors.HexColor('#aaaaaa')),
                ('PADDING',    (0,0), (-1,-1), 4),
                ('VALIGN',     (0,0), (-1,-1), 'MIDDLE'),
            ]))
            story.append(mt)
            story.append(Spacer(1, 4*mm))

            header = [Paragraph('공정', sBold), Paragraph('항목', sBold),
                      Paragraph('점검기준', sBold), Paragraph('기입값', sBold)]
            rows_data = [header]

            for row in payload.get('rows', []):
                proc   = row.get('proc', '') or ''
                item   = row.get('item', '') or ''
                status = row.get('status', '') or ''
                rtype  = row.get('type', '')
                val    = row.get('value', '')
                if rtype == 'okng':
                    display = 'OK' if val == 'ok' else ('NG' if val == 'ng' else '—')
                elif isinstance(val, list):
                    display = ' / '.join(str(v.get('value','')) for v in val if v.get('value'))
                else:
                    display = str(val) if val else '—'
                rows_data.append([Paragraph(proc, sNormal), Paragraph(item, sNormal),
                                   Paragraph(status, sNormal), Paragraph(display, sNormal)])

            ct = Table(rows_data, colWidths=[22*mm, 28*mm, 95*mm, 25*mm], repeatRows=1)
            ct.setStyle(TableStyle([
                ('FONTNAME',       (0,0), (-1,-1), 'Korean'),
                ('FONTSIZE',       (0,0), (-1,-1), 8),
                ('BACKGROUND',     (0,0), (-1,0),  colors.HexColor('#1a3a6b')),
                ('TEXTCOLOR',      (0,0), (-1,0),  colors.white),
                ('FONTNAME',       (0,0), (-1,0),  'KoreanBold'),
                ('GRID',           (0,0), (-1,-1), 0.4, colors.HexColor('#cccccc')),
                ('BACKGROUND',     (0,1), (0,-1),  colors.HexColor('#f5f5f5')),
                ('VALIGN',         (0,0), (-1,-1), 'MIDDLE'),
                ('PADDING',        (0,0), (-1,-1), 4),
                ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f9f9f9')]),
            ]))
            story.append(ct)
            doc.build(story)

            # JSON 저장
            with open(json_path, 'w', encoding='utf-8') as jf:
                json.dump({'line': line, 'shift': shift, 'writer': writer,
                           'date': check_date, 'lot_no': lot_no, 'item_name': item_name,
                           'saved_at': saved_at, 'rows': payload.get('rows', [])},
                          jf, ensure_ascii=False, indent=2)

        except PermissionError:
            return jsonify({"status": "error",
                            "message": f"'{pdf_filename}' 파일이 열려있습니다. 닫은 후 다시 저장해주세요."}), 500
        except Exception as e:
            return jsonify({"status": "error", "message": f"PDF 생성 실패: {str(e)}"}), 500

        return jsonify({"status": "ok", "message": f"저장 완료 — {pdf_filename}"})

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

# ─────────────────────────────────────────
# JSON 불러오기 API
# ─────────────────────────────────────────
@app.route('/api/load_operation_check', methods=['POST'])
@login_required
def load_operation_check():
    try:
        payload    = request.get_json(force=True)
        line       = payload.get('line', '')
        shift      = payload.get('shift', '')
        check_date = payload.get('date', '')

        cfg = load_config()
        op_item = next((i for i in cfg['menu_items']
                        if 'coating' in i.get('template_file', '')
                        or 'operation' in i.get('template_file', '')), None)
        item_id_str = str(op_item['id']) if op_item else '0'
        pdf_path    = cfg['pdf_paths'].get(item_id_str, {}).get(str(line), '')

        if not pdf_path:
            return jsonify({"status": "error", "message": "저장 경로가 설정되지 않았습니다."}), 400

        dt            = datetime.strptime(check_date, '%Y-%m-%d')
        month_folder  = os.path.normpath(os.path.join(pdf_path, f"{dt.month}월"))
        json_filename = f"{dt.strftime('%Y.%m.%d')}.{shift}직.json"
        json_path     = os.path.normpath(os.path.join(month_folder, json_filename))

        if not os.path.exists(json_path):
            return jsonify({"status": "error",
                            "message": f"저장된 데이터가 없습니다.\n({json_filename})"}), 404

        with open(json_path, 'r', encoding='utf-8') as jf:
            data = json.load(jf)
        return jsonify({"status": "ok", "data": data})

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

# ─────────────────────────────────────────
# QR코드 이미지 API
# ─────────────────────────────────────────
@app.route('/api/qr_image')
@login_required
def qr_image():
    try:
        import qrcode, io, base64
        # content 파라미터 우선 (설비 부착용), 없으면 url+section 방식
        content = request.args.get('content', '')
        label   = request.args.get('label', '')
        if not content:
            url     = request.args.get('url', '/')
            section = request.args.get('section', '')
            ngrok_url = app.config.get('NGROK_URL', '')
            base    = ngrok_url if ngrok_url else f"http://{request.host}"
            content = f"{base}{url}" + (f"?section={section}" if section else "")

        qr = qrcode.QRCode(box_size=6, border=2)
        qr.add_data(content)
        qr.make(fit=True)
        img = qr.make_image(fill_color='black', back_color='white')
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        b64 = base64.b64encode(buf.getvalue()).decode()
        return jsonify({"image": f"data:image/png;base64,{b64}", "url": content, "label": label})
    except ImportError:
        return jsonify({"error": "pip install qrcode[pil] 을 실행하세요."}), 500

# ─────────────────────────────────────────
# QR 출력 페이지
# ─────────────────────────────────────────
@app.route('/qr')
@login_required
def qr_page():
    cfg  = load_config()
    logs = [i for i in cfg['menu_items'] if i.get('category') == 'log']
    sheets = [i for i in cfg['menu_items'] if i.get('category') == 'sheet']
    ml = cfg.get('menu_labels', DEFAULT_CONFIG['menu_labels'])
    custom_menus = cfg.get('custom_menus', [])
    return render_template('qr_print.html', logs=logs, sheets=sheets, ml=ml, custom_menus=custom_menus)

# ─────────────────────────────────────────
# 관리자 설정
# ─────────────────────────────────────────
@app.route('/admin/settings', methods=['GET', 'POST'])
@login_required
def admin_settings():
    cfg = load_config()
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'add_menu':
            title         = request.form.get('title', '').strip()
            category      = request.form.get('category', 'log')
            template_file = request.form.get('template_file', 'coating.html').strip()
            if title:
                new_id = max([i.get('id', 0) for i in cfg['menu_items']], default=0) + 1
                cfg['menu_items'].append({'id': new_id, 'category': category,
                                          'title': title, 'url': f'/log/{new_id}',
                                          'icon': 'fa-file-lines', 'template_file': template_file})
                save_config(cfg)
                flash(f"'{title}' 항목이 추가되었습니다.")
        elif action == 'save_line_paths':
            item_id = request.form.get('item_id', '0')
            cfg['pdf_paths'].setdefault(item_id, {})
            for ln in [1, 2, 3, 4]:
                pv = request.form.get(f'path_line_{item_id}_{ln}', '').strip()
                if pv: cfg['pdf_paths'][item_id][str(ln)] = pv
                else:  cfg['pdf_paths'][item_id].pop(str(ln), None)
            save_config(cfg)
            flash("라인별 저장 경로가 설정되었습니다.")
        elif action == 'rename_menu_label':
            label_key = request.form.get('label_key', '')
            new_label = request.form.get('new_label', '').strip()
            if label_key:
                cfg.setdefault('menu_labels', DEFAULT_CONFIG['menu_labels'])
                cfg['menu_labels'][label_key] = new_label
                save_config(cfg)
                flash("메뉴 이름이 변경되었습니다.")
        elif action == 'rename_menu':
            item_id   = int(request.form.get('item_id', 0))
            new_title = request.form.get('new_title', '').strip()
            if new_title:
                for item in cfg['menu_items']:
                    if item.get('id') == item_id:
                        item['title'] = new_title
                        break
                # custom_menus 안 항목도 업데이트
                for cm in cfg.get('custom_menus', []):
                    for it in cm.get('items', []):
                        if it.get('id') == item_id:
                            it['title'] = new_title
                save_config(cfg)
                flash(f"항목 이름이 변경되었습니다.")
        elif action == 'delete_menu':
            item_id = int(request.form.get('item_id', 0))
            cfg['menu_items'] = [i for i in cfg['menu_items'] if i.get('id') != item_id]
            cfg['pdf_paths'].pop(str(item_id), None)
            for cm in cfg.get('custom_menus', []):
                cm['items'] = [i for i in cm.get('items', []) if i.get('id') != item_id]
            save_config(cfg)
            flash("항목이 삭제되었습니다.")
        elif action == 'add_custom_menu':
            title = request.form.get('title', '').strip()
            if title:
                cfg.setdefault('custom_menus', [])
                new_id = 'cm_' + str(len(cfg['custom_menus']) + 1)
                cfg['custom_menus'].append({'id': new_id, 'title': title, 'items': []})
                save_config(cfg)
                flash(f"'{title}' 메뉴가 추가되었습니다.")
        elif action == 'delete_custom_menu':
            menu_id = request.form.get('menu_id', '')
            # 해당 메뉴의 항목들도 menu_items에서 제거
            for cm in cfg.get('custom_menus', []):
                if cm['id'] == menu_id:
                    for it in cm.get('items', []):
                        cfg['menu_items'] = [i for i in cfg['menu_items'] if i.get('id') != it.get('id')]
            cfg['custom_menus'] = [m for m in cfg.get('custom_menus', []) if m['id'] != menu_id]
            save_config(cfg)
            flash("메뉴가 삭제되었습니다.")
        elif action == 'rename_custom_menu':
            menu_id   = request.form.get('menu_id', '')
            new_title = request.form.get('new_title', '').strip()
            for m in cfg.get('custom_menus', []):
                if m['id'] == menu_id:
                    m['title'] = new_title
                    break
            save_config(cfg)
            flash("메뉴 이름이 변경되었습니다.")
        elif action == 'add_custom_menu_item':
            menu_id  = request.form.get('menu_id', '')
            title    = request.form.get('title', '').strip()
            template = request.form.get('template_file', 'coating.html').strip()
            if menu_id and title:
                all_ids = [i.get('id', 0) for i in cfg['menu_items']]
                new_item_id = max(all_ids, default=0) + 1
                for m in cfg.get('custom_menus', []):
                    if m['id'] == menu_id:
                        m.setdefault('items', []).append({
                            'id': new_item_id, 'title': title,
                            'url': f'/log/{new_item_id}', 'template_file': template
                        })
                        break
                cfg['menu_items'].append({
                    'id': new_item_id, 'category': 'custom',
                    'title': title, 'url': f'/log/{new_item_id}',
                    'icon': 'fa-file-lines', 'template_file': template
                })
                save_config(cfg)
                flash(f"'{title}' 항목이 추가되었습니다.")
        # 수정 후 원래 페이지로 돌아가기
        referer = request.referrer or url_for('admin_settings')
        if 'admin/settings' not in referer:
            return redirect(referer)
        return redirect(url_for('admin_settings'))

    logs         = [i for i in cfg['menu_items'] if i.get('category') == 'log']
    sheets       = [i for i in cfg['menu_items'] if i.get('category') == 'sheet']
    ml           = cfg.get('menu_labels', DEFAULT_CONFIG['menu_labels'])
    custom_menus = cfg.get('custom_menus', [])
    tab          = request.args.get('tab', 'additem')
    return render_template('admin_settings.html', logs=logs, sheets=sheets, ml=ml,
                           paths=cfg['pdf_paths'], tab=tab, custom_menus=custom_menus)

# ─────────────────────────────────────────
# 이력 조회
# ─────────────────────────────────────────
@app.route('/admin/logs')
@login_required
def admin_logs():
    cfg  = load_config()
    logs = [i for i in cfg['menu_items'] if i.get('category') == 'log']
    sheets = [i for i in cfg['menu_items'] if i.get('category') == 'sheet']
    ml = cfg.get('menu_labels', DEFAULT_CONFIG['menu_labels'])
    custom_menus = cfg.get('custom_menus', [])
    return render_template('admin_logs.html', logs=logs, sheets=sheets, ml=ml, custom_menus=custom_menus, records=[])

# ─────────────────────────────────────────
# ngrok 시작 + 서버 실행
# ─────────────────────────────────────────
if __name__ == '__main__':
    # 기존 ngrok 프로세스 강제 종료
    try:
        import subprocess
        subprocess.run(['taskkill', '/F', '/IM', 'ngrok.exe'],
                      capture_output=True)
    except Exception:
        pass

    import time
    time.sleep(1)  # 종료 대기

    try:
        from pyngrok import ngrok, conf
        ngrok.kill()
        tunnel     = ngrok.connect(5000)
        public_url = tunnel.public_url
        app.config['NGROK_URL'] = public_url
        print("\n" + "="*55)
        print(f"  🌐  외부 접속 주소: {public_url}")
        print(f"  📱  핸드폰에서 위 주소로 접속하세요")
        print(f"  🔑  ID: tpk  /  PW: asahi2026")
        print("="*55 + "\n")

        try:
            import qrcode
            qr = qrcode.QRCode()
            qr.add_data(public_url)
            qr.make()
            qr.print_ascii(invert=True)
        except Exception:
            pass

    except Exception as e:
        print(f"\n⚠ ngrok 시작 실패: {e}")
        print("로컬 접속: http://localhost:5000\n")

    app.run(host='0.0.0.0', port=5000, debug=True)