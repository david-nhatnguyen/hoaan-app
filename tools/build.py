#!/usr/bin/env python3
"""Hoa An Plastic — static page generator for the inner pages (about, services, products, news, support, contact).

The homepage (/index.html) stays hand-written. Everything else is generated from content/*.json:

  python3 tools/build.py

Output
  Vietnamese pages at the site root (/san-pham/..., /gioi-thieu/...)      <- replaces the old hoaangroup.com URLs
  every other language under /<lang>/ with English slugs (/en/products/..., /de/products/...)
  sitemap.xml (with hreflang alternates), robots.txt, vercel.json redirects (301 from the old .html URLs)

Text
  content items carry {"vi": ..., "en": ...}. The other 15 languages come from content/i18n/<lang>.json
  (English text -> translation) and, for shared UI words, from the homepage dictionaries in assets/i18n/<lang>.js.
  Missing translations fall back to English; content/i18n/_missing.json lists them after each build.

Standard library only.
"""
import urllib.parse
import html
import json
import os
import re
import shutil
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, 'content')
SITE = 'https://hoaangroup.com'
VERSION = '20261231m'          # cache-busting query for css/js
TODAY = date.today().isoformat()

LANGS = ['vi', 'en', 'de', 'pt', 'es', 'fr', 'it', 'ru', 'ko', 'ja', 'ar', 'th', 'tr', 'nl', 'id', 'he', 'hi']
LANG_NAMES = {'vi': 'Tiếng Việt', 'en': 'English', 'de': 'Deutsch', 'pt': 'Português', 'es': 'Español', 'fr': 'Français',
              'it': 'Italiano', 'ru': 'Русский', 'ko': '한국어', 'ja': '日本語', 'ar': 'العربية', 'th': 'ไทย', 'tr': 'Türkçe',
              'nl': 'Nederlands', 'id': 'Bahasa Indonesia', 'he': 'עברית', 'hi': 'हिन्दी'}
OG_LOCALE = {'vi': 'vi_VN', 'en': 'en_US', 'de': 'de_DE', 'pt': 'pt_BR', 'es': 'es_ES', 'fr': 'fr_FR', 'it': 'it_IT', 'ru': 'ru_RU',
             'ko': 'ko_KR', 'ja': 'ja_JP', 'ar': 'ar_AR', 'th': 'th_TH', 'tr': 'tr_TR', 'nl': 'nl_NL', 'id': 'id_ID', 'he': 'he_IL', 'hi': 'hi_IN'}
RTL = {'ar', 'he'}
FONTS = {'ar': 'Noto+Sans+Arabic:wght@300;400;500;700', 'he': 'Noto+Sans+Hebrew:wght@300;400;500;700',
         'th': 'Noto+Sans+Thai:wght@300;400;500;700', 'hi': 'Noto+Sans+Devanagari:wght@300;400;500;700',
         'ko': 'Noto+Sans+KR:wght@300;400;500;700', 'ja': 'Noto+Sans+JP:wght@300;400;500;700'}

EMAIL = 'partners@hoaangroup.com'
WHATSAPP = 'https://wa.me/84347277288'
PHONE_DISPLAY = '+84 347 277 288'
PROFILE_URL = 'https://drive.google.com/file/d/1SdOu69c3YL1HbzWUNBG0_53OL-LPmFM8/view'


# ---------------------------------------------------------------- text / translation
def load_js_dict(path):
    """Read a homepage dictionary (window.HA_I18N[...] = {...}; Object.assign(..., {...}); ...)."""
    out = {}
    if not os.path.exists(path):
        return out
    s = open(path, encoding='utf-8').read()
    for m in re.finditer(r'(?:=|,)\s*(\{.*?\})\s*\)?\s*;', s, re.S):
        try:
            out.update(json.loads(m.group(1)))
        except ValueError:
            pass
    return out


HOME_DICT = {l: load_js_dict(os.path.join(ROOT, 'assets', 'i18n', l + '.js')) for l in LANGS if l != 'en'}
PAGE_DICT = {}
for l in LANGS:
    p = os.path.join(CONTENT, 'i18n', l + '.json')
    PAGE_DICT[l] = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
MISSING = {}
KEYS = set()


def tr(lang, en, vi=None):
    """Translate one English string. vi may be given explicitly (content items carry their own Vietnamese)."""
    if en is None:
        return ''
    KEYS.add(en)
    if lang == 'en':
        return en
    if lang == 'vi' and vi:
        return vi
    v = PAGE_DICT.get(lang, {}).get(en) or HOME_DICT.get(lang, {}).get(en)
    if v:
        return v
    if lang == 'vi' and vi is None:
        MISSING.setdefault(lang, set()).add(en)
        return en
    MISSING.setdefault(lang, set()).add(en)
    return en


def t(lang, obj):
    """Text from a content object {"vi","en"} (or a plain English string)."""
    if obj is None:
        return ''
    if isinstance(obj, str):
        return tr(lang, obj)
    return tr(lang, obj.get('en', ''), obj.get('vi'))


def e(s):
    return html.escape(s or '', quote=True)


def slugify(s):
    s = s.lower()
    s = re.sub(r'[àáạảãâầấậẩẫăằắặẳẵ]', 'a', s)
    s = re.sub(r'[èéẹẻẽêềếệểễ]', 'e', s)
    s = re.sub(r'[ìíịỉĩ]', 'i', s)
    s = re.sub(r'[òóọỏõôồốộổỗơờớợởỡ]', 'o', s)
    s = re.sub(r'[ùúụủũưừứựửữ]', 'u', s)
    s = re.sub(r'[ỳýỵỷỹ]', 'y', s)
    s = s.replace('đ', 'd')
    s = re.sub(r'[^a-z0-9]+', '-', s).strip('-')
    return re.sub(r'-{2,}', '-', s)


# UI words used by the templates: English -> Vietnamese (other languages: dictionaries)
UI_VI = {
    'Filter': 'Lọc', 'All filters': 'Tất cả bộ lọc', 'Close': 'Đóng', 'Clear': 'Bỏ chọn', 'Clear all': 'Xóa tất cả',
    'Show {n} results': 'Xem {n} kết quả', 'Show {n} more products': 'Xem thêm {n} sản phẩm', '{n} products': '{n} sản phẩm',
    'Sort by:': 'Sắp xếp theo:', 'Featured': 'Nổi bật', 'Name A–Z': 'Tên A–Z', 'Small to large': 'Nhỏ đến lớn', 'Large to small': 'Lớn đến nhỏ',
    'Category': 'Danh mục', 'Producer': 'Nhà sản xuất', 'Material': 'Chất liệu', 'Size': 'Kích thước', 'Capacity': 'Dung tích', 'Features': 'Tính năng',
    'Length under 400 mm': 'Dài dưới 400 mm', 'Length 400–550 mm': 'Dài 400–550 mm', 'Length over 550 mm': 'Dài trên 550 mm',
    'Up to 5 L': 'Đến 5 L', '10–15 L': '10–15 L', '18 L and up': 'Từ 18 L',
    'With lid': 'Có nắp', 'Castors': 'Có bánh xe', 'Stackable': 'Xếp chồng được', 'Handles': 'Có tay cầm', 'Logo printing': 'In logo',
    'No products match these filters.': 'Không có sản phẩm phù hợp với bộ lọc này.', 'Remove filter': 'Bỏ lọc',
    'Contact for price': 'Liên hệ báo giá', 'SGS-verified factory': 'Nhà máy SGS xác minh', 'Get a quote': 'Báo giá',
    'Home': 'Trang chủ', 'About us': 'Giới thiệu', 'OEM services': 'Gia công/OEM', 'Products': 'Sản phẩm', 'News': 'Tin tức',
    'Careers': 'Tuyển dụng', 'Contact': 'Liên hệ', 'Customer support': 'Hỗ trợ khách hàng',
    'All news': 'Tất cả tin tức', 'Internal news': 'Tin nội bộ', 'Plastics knowledge': 'Kiến thức nhựa',
    'OEM product lines': 'Dòng sản phẩm OEM', 'Garden hoses': 'Ống tưới vườn', 'Construction tools': 'Dụng cụ xây dựng',
    'Packaging & household': 'Bao bì & gia dụng', 'Automotive & electronics': 'Ô tô & điện tử',
    'Product type': 'Loại sản phẩm', 'Previous': 'Trước', 'Next': 'Tiếp', 'Inside the factory': 'Bên trong nhà máy', 'Capacity you can see': 'Năng lực thể hiện qua từng hình ảnh', 'Product line': 'Dòng sản phẩm', 'All products': 'Tất cả sản phẩm',
    'Resin producers we supply': 'Nhà sản xuất hạt nhựa chúng tôi cung cấp', 'Shop by product line': 'Chọn theo dòng sản phẩm',
    'Virgin resin from leading producers, with clear documentation of origin.': 'Hạt nhựa nguyên sinh từ các nhà sản xuất hàng đầu, có chứng từ nguồn gốc rõ ràng.',
    'Company news': 'Tin doanh nghiệp', 'Featured': 'Nổi bật', 'Most read': 'Đọc nhiều', 'Topics': 'Chủ đề', 'min read': 'phút đọc',
    'More articles': 'Bài viết khác',
    'Call or WhatsApp': 'Gọi hoặc WhatsApp', 'Capabilities': 'Năng lực', 'FAQ': 'Hỏi đáp',
    'Factory visits by appointment in Khai Son Industrial Park, Bac Ninh.': 'Tham quan nhà máy theo lịch hẹn tại KCN Khai Sơn, Bắc Ninh.',
    'From drawing to delivery': 'Từ bản vẽ đến giao hàng', 'Get directions': 'Chỉ đường', 'Help center': 'Trung tâm hỗ trợ',
    'How we work': 'Quy trình làm việc', 'Learn more': 'Tìm hiểu thêm', 'One partner from mold to export': 'Một đối tác từ khuôn mẫu đến xuất khẩu',
    'Other services': 'Dịch vụ khác', 'Our sales team replies within one business day.': 'Đội ngũ kinh doanh phản hồi trong vòng một ngày làm việc.',
    'Products made for our partners': 'Sản phẩm đã sản xuất cho đối tác', 'Questions buyers ask': 'Câu hỏi khách hàng thường hỏi',
    'Send an email': 'Gửi email', 'Still need help?': 'Cần thêm hỗ trợ?', 'Visit our factory': 'Tham quan nhà máy',
    'What to include in your request': 'Thông tin nên gửi kèm yêu cầu', 'What we offer': 'Dịch vụ của chúng tôi', 'Why Hoa An': 'Vì sao chọn Hòa An',
    'Policies': 'Chính sách', 'Read more': 'Đọc tiếp', 'Clamping force': 'Lực ép', 'Injection molding machines': 'Máy ép nhựa', 'Application': 'Ứng dụng', 'Resin': 'Hạt nhựa', 'View more': 'Xem thêm',
    'All products': 'Tất cả sản phẩm', 'View all': 'Xem tất cả', 'View product': 'Xem sản phẩm', 'View details': 'Xem chi tiết',
    'Request a Quote': 'Yêu cầu báo giá', 'Chat now': 'Chat ngay', 'Specifications': 'Thông số kỹ thuật',
    'Highlights': 'Ưu điểm nổi bật', 'Applications': 'Ứng dụng', 'Frequently asked questions': 'Câu hỏi thường gặp',
    'Related products': 'Sản phẩm liên quan', 'Model': 'Mã', 'products': 'sản phẩm', 'Product categories': 'Danh mục sản phẩm',
    'Read more': 'Đọc tiếp', 'Back to news': 'Quay lại tin tức', 'Latest news': 'Tin mới nhất', 'Published': 'Ngày đăng',
    'Need a custom version?': 'Cần phiên bản theo yêu cầu?',
    'Hoa An can mold this item in your colors, with your logo and packaging, or develop a new mold from your drawing.':
        'Hòa An có thể sản xuất sản phẩm này theo màu sắc, logo và bao bì của bạn, hoặc phát triển khuôn mới theo bản vẽ.',
    'Send us your drawing, sample or target quantity – we reply within one business day.':
        'Gửi bản vẽ, mẫu hoặc số lượng dự kiến – chúng tôi phản hồi trong vòng một ngày làm việc.',
    'Talk to our sales team': 'Trao đổi với đội ngũ kinh doanh',
    'Photos coming soon': 'Ảnh đang cập nhật', 'Breadcrumb': 'Điều hướng', 'Menu': 'Menu', 'Close': 'Đóng', 'Language': 'Ngôn ngữ',
    'Mobile / WhatsApp / WeChat': 'Di động / WhatsApp / WeChat', 'Email': 'Email', 'Website': 'Website',
    'Factory No. 1': 'Nhà máy số 1', 'Factory No. 2': 'Nhà máy số 2', 'Hanoi office': 'Văn phòng Hà Nội', 'Hotline': 'Hotline',
    'Find us': 'Bản đồ', 'Open in Google Maps': 'Mở trên Google Maps', 'Get in touch': 'Liên hệ với chúng tôi',
    'Contact details': 'Thông tin liên hệ', 'Subcategories': 'Nhóm sản phẩm', 'In this section': 'Trong mục này',
    'Explore': 'Khám phá', 'Our people': 'Cán bộ công nhân viên', 'Gallery': 'Hình ảnh',
    'This range is being updated. Contact us for the full catalogue and current models.':
        'Danh mục đang được cập nhật. Liên hệ để nhận catalogue đầy đủ và các mẫu hiện có.',
    'Previous image': 'Ảnh trước', 'Next image': 'Ảnh tiếp theo', 'Open image': 'Mở ảnh',
    'Sitemap': 'Sơ đồ trang', 'Policies': 'Chính sách', 'Main menu': 'Menu chính',
    'OEM & ODM plastic injection molding · In-house tooling · Bac Ninh, Vietnam':
        'Ép nhựa OEM & ODM · Chế tạo khuôn tại xưởng · Bắc Ninh, Việt Nam',
    'Vietnamese manufacturer providing OEM & ODM services': 'Nhà sản xuất Việt Nam cung cấp dịch vụ OEM & ODM',
    'All rights reserved.': 'Bảo lưu mọi quyền.',
    'Download company profile': 'Tải hồ sơ năng lực',
    'About Hoa An': 'Giới thiệu Hòa An', 'Overview': 'Tổng quan', 'From our CEO': 'Thông điệp lãnh đạo',
    'What drives us': 'Định hướng phát triển', 'How we are organized': 'Cơ cấu tổ chức', 'Since 2006': 'Từ năm 2006',
    'Download': 'Tải về', 'Founded in Bac Ninh': 'Thành lập tại Bắc Ninh', 'Factory site': 'Tổng diện tích nhà máy',
    'Quality management': 'Hệ thống quản lý chất lượng',
    # support + contact pages v2
    'Reply within one business day': 'Phản hồi trong 1 ngày làm việc', 'Warranty up to 12 months': 'Bảo hành tối đa 12 tháng',
    '1-for-1 replacement for transport damage': 'Đổi mới 1–1 nếu hư hỏng khi vận chuyển',
    'Meeting with customers at Hoa An': 'Làm việc cùng khách hàng tại Hòa An', 'Partners at Hoa An': 'Đối tác tại Hòa An',
    'If a product has a problem': 'Khi sản phẩm gặp sự cố', 'Tell us': 'Báo cho Hòa An',
    'Send photos, the order number and a short description by email or WhatsApp.': 'Gửi ảnh sản phẩm, mã đơn hàng và mô tả ngắn qua email hoặc WhatsApp.',
    'We check': 'Kiểm tra & trao đổi', 'Our staff review the case and agree the solution with you.': 'Nhân viên Hòa An kiểm tra và thống nhất phương án xử lý với khách hàng.',
    'Replace 1-for-1': 'Đổi mới 1–1',
    'Products damaged in transport or installation are replaced 1-for-1 within the warranty period.': 'Sản phẩm hư hỏng, vỡ khi vận chuyển hoặc lắp đặt được đổi mới 1–1 trong thời gian bảo hành.',
    'Have another question?': 'Bạn còn câu hỏi khác?',
    'Khai Son Industrial Park, Bac Ninh': 'KCN Khai Sơn, Bắc Ninh',
    'Customers visiting the Hoa An factory': 'Khách hàng tham quan nhà máy Hòa An', 'Aerial view of the Hoa An factory': 'Toàn cảnh nhà máy Hòa An từ trên cao',
    'Meet us at the factory': 'Gặp gỡ tại nhà máy',
    'Customers and partners are welcome to see our production lines in person, by appointment.': 'Khách hàng và đối tác luôn được chào đón tham quan trực tiếp dây chuyền sản xuất theo lịch hẹn.',
    'Welcome at the factory': 'Đón tiếp tại nhà máy', 'Our team welcomes you at Khai Son Industrial Park, Bac Ninh.': 'Đội ngũ Hòa An đón tiếp đoàn tại KCN Khai Sơn, Bắc Ninh.',
    'Walk the production floor': 'Tham quan dây chuyền', 'See the mold shop, injection machines, robots and quality checks in action.': 'Xem trực tiếp xưởng khuôn, máy ép, robot và khâu kiểm tra chất lượng.',
    'Technical meeting': 'Làm việc kỹ thuật', 'Review drawings, samples and the production plan with our engineers and sales team.': 'Trao đổi bản vẽ, mẫu và kế hoạch sản xuất cùng kỹ sư và đội ngũ kinh doanh.',
    'Book a factory visit': 'Đặt lịch tham quan',
}


def ui(lang, en):
    return tr(lang, en, UI_VI.get(en))


# ---------------------------------------------------------------- content + routes
def load(name):
    p = os.path.join(CONTENT, name + '.json')
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else []


IMAGES = {}
_ip = os.path.join(CONTENT, 'images.json')
if os.path.exists(_ip):
    IMAGES = json.load(open(_ip, encoding='utf-8'))


def img_src(src, size='full'):
    """Local optimised copy of an old-site image if fetched (content/images.json), else the original URL."""
    m = IMAGES.get(src)
    if m:
        return '/' + (m['thumb'] if size == 'thumb' else m['full'])
    return src


def img_dims(src, size='full'):
    m = IMAGES.get(src)
    if m:
        return m.get('tw' if size == 'thumb' else 'w', 800), m.get('th' if size == 'thumb' else 'h', 600)
    return 800, 600


class Node:
    def __init__(self, nid, kind, vi_path, en_path, title, data=None, parent=None):
        self.id, self.kind, self.vi_path, self.en_path = nid, kind, vi_path, en_path
        self.title, self.data, self.parent = title, data or {}, parent
        self.children = []
        self.short = None
        self.anchor = None      # set for sections that live inside their parent's landing page
        self.home_anchor = None  # set for menu entries that point at a homepage section (no page of their own)

    def path(self, lang):
        if self.home_anchor:
            return '/?lang=' + lang + '#' + self.home_anchor
        if self.anchor:
            return NODES[self.parent].path(lang) + '#' + self.anchor
        if lang == 'vi':
            return self.vi_path
        return '/' + lang + self.en_path

    def url(self, lang):
        return SITE + self.path(lang)


NODES = {}
REDIRECTS = {}   # old slug -> vi path


def add(node, old=None):
    NODES[node.id] = node
    if node.parent and node.parent in NODES:
        NODES[node.parent].children.append(node.id)
    if old:
        for o in ([old] if isinstance(old, str) else old):
            REDIRECTS[o] = node.vi_path
    return node


PAGES = {p['old']: p for p in load('pages')}
CATS = {c['old']: c for c in load('categories')}
PRODUCTS = []
for b in ('products-resin', 'products-bins', 'products-solid', 'products-misc', 'products-paint'):
    PRODUCTS += load(b)

T = lambda vi, en: {'vi': vi, 'en': en}   # noqa: E731


def page_title(old, vi, en):
    p = PAGES.get(old)
    return p['title'] if p and p.get('title') else T(vi, en)


# sections
add(Node('about', 'hub', '/gioi-thieu', '/about', page_title('gioi-thieu', 'Giới thiệu', 'About us'), PAGES.get('gioi-thieu')), 'gioi-thieu')
for old, vi, en, tvi, ten in [
    ('thong-diep-ceo', 'thong-diep-ceo', 'ceo-message', 'Thông điệp CEO', 'CEO message'),
    ('su-menh-tam-nhin', 'su-menh-tam-nhin', 'mission-vision', 'Sứ mệnh – Tầm nhìn', 'Mission & vision'),
    ('so-do-to-chuc', 'so-do-to-chuc', 'organization', 'Sơ đồ tổ chức', 'Organization chart'),
    ('lich-su-hinh-thanh', 'lich-su-hinh-thanh', 'history', 'Lịch sử hình thành', 'Our history'),
    ('ho-so-nang-luc', 'ho-so-nang-luc', 'company-profile', 'Hồ sơ năng lực', 'Capability profile'),
]:
    add(Node('page:' + old, 'page', '/gioi-thieu/' + vi, '/about/' + en, page_title(old, tvi, ten), PAGES.get(old), 'about'), old).short = T(tvi, ten)

# About is ONE landing page: its former sub-pages become sections (#anchors) of /gioi-thieu
ABOUT_ANCHORS = {'page:thong-diep-ceo': 'ceo-message', 'page:su-menh-tam-nhin': 'mission-vision',
                 'page:so-do-to-chuc': 'organization', 'page:lich-su-hinh-thanh': 'history', 'page:ho-so-nang-luc': 'company-profile'}
for _id, _a in ABOUT_ANCHORS.items():
    NODES[_id].kind, NODES[_id].anchor = 'anchor', _a
for _o, _d in list(REDIRECTS.items()):
    if _d.startswith('/gioi-thieu/'):
        REDIRECTS[_o] = '/gioi-thieu'

add(Node('services', 'hub', '/gia-cong-oem', '/oem-services', page_title('dich-vu', 'Gia công & OEM', 'OEM services'), PAGES.get('dich-vu')), 'dich-vu')
for old, vi, en, tvi, ten in [
    ('gia-cong-san-xuat-nhua', 'gia-cong-nhua', 'contract-molding', 'Gia công sản xuất nhựa', 'Contract plastic molding'),
    ('san-pham-oem', 'oem-odm', 'oem-odm', 'OEM/ODM', 'OEM/ODM'),
    ('thiet-ke-che-tao-khuon-mau', 'thiet-ke-khuon-mau', 'mold-design', 'Thiết kế & chế tạo khuôn mẫu', 'Mold design & making'),
]:
    add(Node('page:' + old, 'page', '/gia-cong-oem/' + vi, '/oem-services/' + en, page_title(old, tvi, ten), PAGES.get(old), 'services'), old).short = T(tvi, ten)

add(Node('products', 'hub', '/san-pham', '/products', T('Sản phẩm', 'Products')), 'san-pham')
CAT_ORDER = ['hat-nhua-nguyen-sinh', 'nhua-cong-nghiep', 'khay-nhua-dac-song-dac', 'khay-nhua-rong-song-nhua', 'khay-linh-kien',
             'vo-thung-son', 'nhua-cong-nghiep-thiet-bi-chan-nuoi-xay-dung', 'san-nhua', 'khuon-gach', 'khay-ro-dung-con-giong',
             'ro-dung-hoa-qua', 'vo-xo-dau-mo', 'vo-xo-dau-nhot', 'vo-xo-mo']
CAT_EN = {'hat-nhua-nguyen-sinh': 'virgin-plastic-resin', 'nhua-cong-nghiep': 'industrial-plastics',
          'khay-nhua-dac-song-dac': 'solid-crates', 'khay-nhua-rong-song-nhua': 'vented-crates', 'khay-linh-kien': 'parts-bins',
          'vo-thung-son': 'paint-buckets', 'nhua-cong-nghiep-thiet-bi-chan-nuoi-xay-dung': 'livestock-construction',
          'san-nhua': 'plastic-slatted-floors', 'khuon-gach': 'brick-molds', 'khay-ro-dung-con-giong': 'seedling-trays',
          'ro-dung-hoa-qua': 'fruit-baskets', 'vo-xo-dau-mo': 'oil-grease-pails', 'vo-xo-dau-nhot': 'oil-pails', 'vo-xo-mo': 'grease-pails'}
CAT_SHORT = {  # short names for menus (the content names can be long)
    'nhua-cong-nghiep-thiet-bi-chan-nuoi-xay-dung': T('Thiết bị chăn nuôi & xây dựng', 'Livestock & construction'),
}
for old in CAT_ORDER:
    c = CATS.get(old, {'old': old, 'name': T(old, CAT_EN[old].replace('-', ' ').title()), 'parent': None})
    parent = c.get('parent') or None
    add(Node('cat:' + old, 'category', '/san-pham/' + old, '/products/' + CAT_EN[old], c['name'], c,
             'cat:' + parent if parent else 'products'), old)

for p in PRODUCTS:
    cat = NODES.get('cat:' + p['category'])
    if not cat:
        print('! unknown category', p['category'], 'for', p['old'], file=sys.stderr)
        continue
    en_slug = slugify(p['name']['en'])
    add(Node('prod:' + p['slug'], 'product', cat.vi_path + '/' + p['slug'], cat.en_path + '/' + en_slug, p['name'], p, cat.id), p['old'])

add(Node('news', 'hub', '/tin-tuc', '/news', T('Tin tức', 'News')), ['tin-tuc'])
add(Node('news:internal', 'newslist', '/tin-tuc/noi-bo', '/news/internal', T('Tin nội bộ', 'Internal news'), {'cat': 'internal'}, 'news'), 'tin-noi-bo')
add(Node('news:knowledge', 'newslist', '/tin-tuc/kien-thuc-nhua', '/news/plastics-knowledge', T('Kiến thức nhựa', 'Plastics knowledge'),
         {'cat': 'knowledge'}, 'news'), ['nhua-pp', 'nhua-abs'])
for old, p in PAGES.items():
    if p.get('type') == 'news':
        slug = p.get('slug', old).strip('-')
        add(Node('article:' + slug, 'article', '/tin-tuc/' + slug, '/news/' + slugify(p['title']['en']), p['title'], p, 'news'), old)

add(Node('news:company', 'newslist', '/tin-tuc/doanh-nghiep', '/news/company', T('Tin doanh nghiệp', 'Company news'), {'cat': 'company'}, 'news'))
# sample articles (content/news-extra.json, "sample": true) – placeholders until the client sends real news
for p in load('news-extra'):
    p = dict(p, type='news')
    add(Node('article:' + p['slug'], 'article', '/tin-tuc/' + p['slug'], '/news/' + slugify(p['title']['en']), p['title'], p, 'news'))
NEWS_LISTS = ['news', 'news:company', 'news:internal', 'news:knowledge']

add(Node('careers', 'page', '/tuyen-dung', '/careers', page_title('thong-tin-tuyen-dung', 'Tuyển dụng', 'Careers'),
         PAGES.get('thong-tin-tuyen-dung')), 'thong-tin-tuyen-dung')
# 'phan-hoi-tu-khach-hang' (old testimonials) is left out: they used stock portraits and look like placeholders.
SUPPORT_OLD = ['ho-tro-khach-hang', 'chinh-sach-khach-hang', 'quy-dinh-thanh-toan', 'cau-hoi-thuong-gap', 'y-kien-dong-gop-',
               'ly-do-chon-chung-toi']
add(Node('support', 'support', '/ho-tro-khach-hang', '/support', T('Hỗ trợ khách hàng', 'Customer support'),
         {'parts': [PAGES[o] for o in SUPPORT_OLD if o in PAGES]}), SUPPORT_OLD + ['phan-hoi-tu-khach-hang'])
add(Node('contact', 'contact', '/lien-he', '/contact', T('Liên hệ', 'Contact'), PAGES.get('lien-he')), 'lien-he')

# OEM product lines: the homepage catalogue (tools/catalog.py) gets one list page per line; cards open product.html?id=
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import catalog as CATALOG  # noqa: E402
OEM_LINES_DEF = [('garden', 'ong-tuoi-vuon', 'garden-hoses', 'Ống tưới vườn', 'prod-garden.webp'),
                 ('construction', 'dung-cu-xay-dung', 'construction-tools', 'Dụng cụ xây dựng', 'prod-construction.webp'),
                 ('packaging', 'bao-bi-gia-dung', 'packaging-household', 'Bao bì & gia dụng', 'prod-household.webp'),
                 ('automotive', 'o-to-dien-tu', 'automotive-electronics', 'Ô tô & điện tử', 'prod-auto.webp')]
for _cat, _vi, _en, _tvi, _img in OEM_LINES_DEF:
    _c = CATALOG.CATS[_cat]
    add(Node('oem:' + _cat, 'oemline', '/san-pham/' + _vi, '/products/' + _en, T(_tvi, _c['label']),
             {'cat': _cat, 'cover': _img, 'items': [q for q in CATALOG.PRODUCTS if q['cat'] == _cat]}, 'products'))


def home_path(lang):
    return '/?lang=' + lang


def products_in(cat_id, deep=True):
    out = []
    for cid in NODES[cat_id].children:
        n = NODES[cid]
        if n.kind == 'product':
            out.append(n)
        elif deep and n.kind == 'category':
            out += products_in(cid)
    return out


def subcats(cat_id):
    return [NODES[c] for c in NODES[cat_id].children if NODES[c].kind == 'category']


def first_image(node):
    imgs = node.data.get('images') or []
    if imgs:
        return imgs[0]
    for p in products_in(node.id) if node.kind == 'category' else []:
        if p.data.get('images'):
            return p.data['images'][0]
    for s in node.data.get('sections', []) or []:
        if s.get('images'):
            return s['images'][0]
    return None


# ---------------------------------------------------------------- icons
ICON = {
    'mail': '<rect x="3.5" y="5.5" width="17" height="13" rx="2"/><path d="m4 7 8 6 8-6"/>',
    'chat': '<path d="M20 11.5a8 8 0 0 1-11.6 7.1L4 20l1.4-4.2A8 8 0 1 1 20 11.5z"/>',
    'phone': '<path d="M6.6 3.5h2.6l1.5 4-1.9 1.3a11 11 0 0 0 6.4 6.4l1.3-1.9 4 1.5v2.6a2 2 0 0 1-2.2 2A16.5 16.5 0 0 1 4.6 5.7a2 2 0 0 1 2-2.2z"/>',
    'globe': '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.4 2.6 3.6 5.4 3.6 8.5s-1.2 5.9-3.6 8.5c-2.4-2.6-3.6-5.4-3.6-8.5S9.6 6.1 12 3.5z"/>',
    'pin': '<path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.4"/>',
    'arrow': '<path d="M5 12h14M13 6l6 6-6 6"/>',
    'chev': '<path d="m6 9 6 6 6-6"/>',
    'chevr': '<path d="m9.5 6 6 6-6 6"/>',
    'check': '<path d="m5.8 12.3 4 4 8.4-8.6"/>',
    'menu': '<path d="M4 7h16M4 12h16M4 17h16"/>',
    'x': '<path d="M6 6l12 12M18 6 6 18"/>',
    'home': '<path d="M3.5 10.5 12 4l8.5 6.5"/><path d="M5.5 9v10.5h4.5v-6h4v6h4.5V9"/>',
    'clock': '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    'box': '<path d="m12 3.5 8 4v9l-8 4-8-4v-9z"/><path d="m4 7.5 8 4 8-4M12 11.5v9"/>',
    'filter': '<path d="M4 5h16l-6.2 7.4V18l-3.6 2v-7.6z"/>',
    'plus': '<circle cx="12" cy="12" r="9"/><path d="M12 8v8M8 12h8"/>',
    'image': '<rect x="3.5" y="4.5" width="17" height="15" rx="2"/><circle cx="9" cy="10" r="1.8"/><path d="m4 18 5.5-5.5 4 4 2.5-2.5 4 4"/>',
}


def icon(name, cls=''):
    return f'<svg{" class=" + chr(34) + cls + chr(34) if cls else ""} viewBox="0 0 24 24" aria-hidden="true">{ICON[name]}</svg>'


VMARK = ('<span class="vmark" role="img" aria-label="Verified" data-no-i18n><svg class="vmark-v" viewBox="0 0 22 21" aria-hidden="true">'
         '<defs><linearGradient id="vm-g{n}" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#4fb0ff"/><stop offset=".55" '
         'stop-color="#2a7be8"/><stop offset="1" stop-color="#1a5bd0"/></linearGradient></defs><path d="M0 .5h6.4l4.9 13.9L16.3.5H22l-7.9 20H7.9z" '
         'fill="url(#vm-g{n})"/></svg><span class="vmark-t" aria-hidden="true">erified</span></span>')
CRED_CK = '<svg class="cred-ck" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="10"/><path d="m5.8 10.3 2.8 2.8 5.6-6"/></svg>'


# ---------------------------------------------------------------- layout pieces
def head(lang, node, title, desc, image=None, jsonld=None):
    alts = ''.join(f'<link rel="alternate" hreflang="{l}" href="{e(node.url(l))}">' for l in LANGS)
    alts += f'<link rel="alternate" hreflang="x-default" href="{e(node.url("vi"))}">'
    font = f'&family={FONTS[lang]}' if lang in FONTS else ''
    og_img = SITE + img_src(image['src']) if image and img_src(image['src']).startswith('/') else (image['src'] if image else SITE + '/assets/img/intro-factory.webp')
    ld = ''
    if jsonld:
        ld = '<script type="application/ld+json">' + json.dumps(jsonld, ensure_ascii=False).replace('</', '<\\/') + '</script>'
    return f'''<!doctype html>
<html lang="{lang}"{' dir="rtl"' if lang in RTL else ''}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{e(node.url(lang))}">
{alts}
<meta property="og:type" content="{'product' if node.kind == 'product' else 'article' if node.kind == 'article' else 'website'}">
<meta property="og:site_name" content="Hoa An Plastic">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{e(node.url(lang))}">
<meta property="og:image" content="{e(og_img)}">
<meta property="og:locale" content="{OG_LOCALE[lang]}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/assets/img/logo.svg?v=3" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Roboto+Condensed:wght@500;700&family=Roboto:wght@300;400;500;700;900{font}&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/css/styles.css?v={VERSION}">
<link rel="stylesheet" href="/assets/css/nav.css?v={VERSION}">
<link rel="stylesheet" href="/assets/css/pages.css?v={VERSION}">
<link rel="stylesheet" href="/assets/css/search.css?v={VERSION}">
{ld}
</head>
'''


def header(lang):
    return f'''<header class="site-header site-header--center site-header--inner">
  <div class="container header-inner">
    <a class="header-logo" href="{home_path(lang)}" aria-label="Hoa An Plastic"><img src="/assets/img/logo.svg?v=3" alt="Hoa An Plastic" width="706" height="601"></a>
    <div class="header-info">
      <div class="company-head"><p class="company-name">{e(tr(lang, 'HOA AN IMPORT EXPORT JOINT STOCK COMPANY', 'CÔNG TY CỔ PHẦN XUẤT NHẬP KHẨU HÒA AN'))}</p></div>
      <p class="company-tagline">{e(ui(lang, 'Vietnamese manufacturer providing OEM & ODM services'))}</p>
      <ul class="company-meta">
        <li class="meta-verified">{VMARK.format(n=1)}<span>{e(tr(lang, 'Custom manufacturer', 'Nhà sản xuất theo yêu cầu'))}</span></li>
        <li><span class="tip">{icon('clock')}{e(tr(lang, '20+ yrs', '20+ năm'))}</span></li>
        <li><a class="meta-loc" href="{e(NODES['contact'].path(lang))}">{icon('pin')}<span>{e(tr(lang, 'Bac Ninh, Vietnam', 'Bắc Ninh, Việt Nam'))}</span></a></li>
      </ul>
    </div>
    <div class="header-actions">
      <span class="sgs-tab sgs-tab--2"><span class="hd-mark" data-no-i18n>{CRED_CK}<span class="hd-a">Audited</span><span class="sgs-by">by</span><img class="thd-logo" src="/assets/img/thd-mark.svg" width="20" height="20" alt=""><span class="sgs-by">The Home Depot</span></span><span class="sgs-mark" data-no-i18n>{CRED_CK}{VMARK.format(n=2)}<span class="sgs-by">by</span><span class="sgs-by">SGS Group</span></span></span>
      <a class="btn-contact" href="mailto:{EMAIL}">{icon('mail')}{e(ui(lang, 'Request a Quote'))}</a>
      <a class="btn-chat" href="{WHATSAPP}" target="_blank" rel="noopener">{icon('chat')}{e(ui(lang, 'Chat now'))}</a>
    </div>
  </div>
</header>
'''


def menu_link(lang, nid, label=None, cls='', home=False, current=None):
    n = NODES[nid]
    cur = ' aria-current="page"' if nid == current else ''
    dp = f' data-page="{e(nid)}"' if home else ''
    path = n.path(lang)
    if home and n.home_anchor:                 # a section of the homepage itself: plain #anchor there
        path, dp = '#' + n.home_anchor, ''
    return f'<a{" class=" + chr(34) + cls + chr(34) if cls else ""} href="{e(path)}"{dp}{cur}>{e(label or t(lang, n.short or n.title))}</a>'


def cat_label(lang, old):
    return t(lang, CAT_SHORT.get(old) or NODES['cat:' + old].title)


LUCIDE = json.load(open(os.path.join(ROOT, 'tools', 'lucide.json'), encoding='utf-8'))['icons']   # Lucide, ISC licence


def lu(name, cls='lu'):
    return (f'<svg class="{cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{LUCIDE[name]}</svg>')


MENU_IMG_TRIED = set()


def menu_img(src):
    """A 128 px copy of a catalogue image for the menu tiles (keeps the mega menu light)."""
    th = img_src(src, 'thumb')
    if not th.startswith('/assets/'):
        return th
    srcf = os.path.join(ROOT, th.lstrip('/'))
    name = os.path.basename(th)
    if name.endswith('.webp'):          # sips reads webp but cannot write it
        name = name[:-5] + '.jpg'
    out = os.path.join(ROOT, 'assets', 'img', 'site', 'menu', name)
    if not os.path.exists(out) and os.path.exists(srcf) and srcf not in MENU_IMG_TRIED:
        MENU_IMG_TRIED.add(srcf)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        import subprocess
        subprocess.run(['sips', '-Z', '128', '-s', 'format', 'jpeg', srcf, '--out', out], capture_output=True)
    return '/assets/img/site/menu/' + name if os.path.exists(out) else th


NAV_ICON = {'home': 'house', 'about': 'building-2', 'services': 'factory', 'products': 'package', 'news': 'newspaper',
            'support': 'headset', 'contact': 'phone'}
TILE_ICON = {'about': 'building-2', 'page:thong-diep-ceo': 'message-square-quote', 'page:su-menh-tam-nhin': 'target',
             'page:so-do-to-chuc': 'network', 'page:lich-su-hinh-thanh': 'history', 'page:ho-so-nang-luc': 'file-down',
             'page:gia-cong-san-xuat-nhua': 'cog', 'page:san-pham-oem': 'layers', 'page:thiet-ke-che-tao-khuon-mau': 'drafting-compass',
             'news': 'newspaper', 'news:internal': 'users', 'news:knowledge': 'book-open', 'careers': 'briefcase-business',
             'cat:san-nhua': 'grid-3x3', 'cat:khuon-gach': 'brick-wall', 'cat:khay-ro-dung-con-giong': 'sprout', 'cat:ro-dung-hoa-qua': 'apple',
             'cat:vo-xo-dau-nhot': 'fuel', 'cat:vo-xo-mo': 'cylinder'}
OEM_LINES = [('garden-hoses', 'Garden hoses', 'prod-garden.webp'), ('construction-tools', 'Construction tools', 'prod-construction.webp'),
             ('packaging-household', 'Packaging & household', 'prod-household.webp'), ('automotive-electronics', 'Automotive & electronics', 'prod-auto.webp')]


def node_thumb(nid):
    """Photo for a menu tile: the node's own image, else its first product's."""
    n = NODES[nid]
    im = first_image(n)
    if not im:
        items = products_in(nid) if n.kind == 'category' else []
        im = next((first_image(p) for p in items if first_image(p)), None)
    return menu_img(im['src']) if im else None


def menu_items(lang, current=None, home=False):
    """The <li> items of the one main menu (icon + label; panels of tiles grouped under a title with "View all").
    home=True: the homepage copy (links carry data-page so main.js points them at the active language;
    Home and the OEM lines are #anchors on the homepage itself)."""
    chain = set()
    n = NODES.get(current)
    while n:
        chain.add(n.id)
        n = NODES.get(n.parent) if n.parent else None

    def href(nid):
        if home and NODES[nid].home_anchor:
            return f'href="#{NODES[nid].home_anchor}"'
        return f'href="{e(NODES[nid].path(lang))}"' + (f' data-page="{e(nid)}"' if home else '')

    def cur(nid, top=False):
        return ' aria-current="page"' if (nid in chain if top else nid == current) else ''

    def tile(nid, label=None, photo=None, ic=None):
        label = label or t(lang, NODES[nid].short or NODES[nid].title)
        if photo is None:   # auto: catalogue photo for categories/products, icon for pages
            photo = node_thumb(nid) if NODES[nid].kind in ('category', 'product') else ''
        media = (f'<span class="ddp-ph"><img src="{e(photo)}" alt="" width="56" height="56" loading="lazy"></span>' if photo
                 else f'<span class="ddp-ic">{lu(ic or TILE_ICON.get(nid, "box"))}</span>')
        return f'<li><a class="ddp-tile" {href(nid)}{cur(nid)}>{media}<span class="ddp-l">{e(label)}</span></a></li>'

    hp = '' if home else home_path(lang)
    view_all = e(ui(lang, 'View all'))

    def group(title, nid, tiles, cls=''):
        head = (f'<a class="ddp-t" {href(nid)}>{e(title)}</a><a class="ddp-all" {href(nid)}>{view_all}{lu("chevron-right")}</a>' if nid
                else f'<span class="ddp-t">{e(title)}</span>')
        return (f'<div class="ddp-group{" " + cls if cls else ""}"><div class="ddp-h">{head}</div>'
                f'<ul class="ddp-tiles" style="--cols:{tiles.count("<li>")}">{tiles}</ul></div>')

    def cap(tiles, n=5):
        """Products mega: at most n tiles per line (one row); "View all" opens the rest."""
        return ''.join('<li>' + x for x in tiles.split('<li>')[1:][:n])

    def line_tiles(nid):
        """Tiles of an OEM line: one per product type, linking to its list page filtered on that type."""
        out = ''
        for key, en, q in oem_types(NODES[nid]):
            u = NODES[nid].path(lang) + '?f=' + key
            out += (f'<li><a class="ddp-tile" href="{e(u)}"{f" data-page={chr(34)}{e(nid)}{chr(34)} data-q={chr(34)}?f={e(key)}{chr(34)}" if home else ""}>'
                    f'<span class="ddp-ph"><img src="{e(menu_img("/" + q["img"]))}" alt="" width="56" height="56" loading="lazy"></span>'
                    f'<span class="ddp-l">{e(tr(lang, en))}</span></a></li>')
        return out

    def oem_line_tiles():
        return ''.join(f'<li><a class="ddp-tile" {href("oem:" + c)}><span class="ddp-ph ddp-ph--wide"><img src="/assets/img/{img}" alt="" width="84" height="62" loading="lazy"></span>'
                       f'<span class="ddp-l">{e(t(lang, NODES["oem:" + c].title))}</span></a></li>' for c, _, _, _, img in OEM_LINES_DEF)

    about = group(ui(lang, 'About Hoa An'), 'about', tile('about', ui(lang, 'Overview')) + ''.join(tile(c) for c in NODES['about'].children))
    services = (group(ui(lang, 'OEM services'), 'services', ''.join(tile(c) for c in NODES['services'].children))
                + group(ui(lang, 'OEM product lines'), None, oem_line_tiles(), 'ddp-group--oem'))
    # products: one group per line. Catalogue lines: sub-categories, resin by material, buckets by size; OEM lines by product type
    groups = ''
    for old in ['hat-nhua-nguyen-sinh', 'nhua-cong-nghiep', 'vo-thung-son', 'nhua-cong-nghiep-thiet-bi-chan-nuoi-xay-dung', 'vo-xo-dau-mo']:
        cid = 'cat:' + old
        subs = subcats(cid)
        if subs:
            tiles = ''.join(tile(s.id, photo=node_thumb(s.id) or '') for s in subs)
        elif old == 'hat-nhua-nguyen-sinh':
            tiles, seen = '', {}
            for p in products_in(cid):
                m = next((x for x in facets(p)[0] if x.startswith('mat:')), None)
                if m and m not in seen:
                    seen[m] = p
            for m, p in seen.items():
                im = first_image(p)
                u = NODES[cid].path(lang) + '?f=' + m
                tiles += (f'<li><a class="ddp-tile" href="{e(u)}"{f" data-page={chr(34)}{e(cid)}{chr(34)} data-q={chr(34)}?f={e(m)}{chr(34)}" if home else ""}>'
                          + (f'<span class="ddp-ph"><img src="{e(menu_img(im["src"]))}" alt="" width="56" height="56" loading="lazy"></span>' if im else f'<span class="ddp-ic">{lu("disc-3")}</span>')
                          + f'<span class="ddp-l">{e(ui(lang, "Resin") + " " + m[4:].upper())}</span></a></li>')
        else:
            tiles = ''
            for p in products_in(cid):
                sp = spec(p, 'Grade') or spec(p, 'Capacity')
                im = first_image(p)
                tiles += tile(p.id, t(lang, sp['v']) if sp else None, photo=menu_img(im['src']) if im else '')
        groups += group(cat_label(lang, old), cid, cap(tiles))
    for c, _, _, _, _ in OEM_LINES_DEF:
        groups += group(t(lang, NODES['oem:' + c].title), 'oem:' + c, cap(line_tiles('oem:' + c)))
    news = ''.join([tile('news', ui(lang, 'All news')), tile('news:internal'), tile('news:knowledge'), tile('careers', ui(lang, 'Careers'))])
    news = group(ui(lang, 'News'), 'news', news)

    def top(nid, key, label, panel=None, mega=False):
        a = f'<a class="nav-a" {href(nid)}{cur(nid, True)}><span>{e(label)}</span></a>'
        if not panel:
            return f'<li><div class="nav-hit">{a}</div></li>'
        return (f'<li class="has-dd{" has-mega" if mega else ""}"><div class="nav-hit">{a}'
                f'<button class="dd-btn" type="button" aria-expanded="false" aria-label="{e(label)}">{icon("chev")}</button></div>'
                f'<div class="dd {"dd--mega" if mega else "dd--tiles"}">{panel}</div></li>')

    home_a = (f'<li><div class="nav-hit"><a class="nav-a" href="#top"><span>{e(ui(lang, "Home"))}</span></a></div></li>' if home
              else f'<li><div class="nav-hit"><a class="nav-a" href="{home_path(lang)}"><span>{e(ui(lang, "Home"))}</span></a></div></li>')
    return ''.join([home_a, top('about', 'about', ui(lang, 'About us')), top('services', 'services', ui(lang, 'OEM services'), services),
                    top('products', 'products', ui(lang, 'Products'), groups, mega=True), top('news', 'news', ui(lang, 'News')),
                    top('support', 'support', ui(lang, 'Customer support')), top('contact', 'contact', ui(lang, 'Contact'))])


def navbar(lang, current):
    opts = ''.join(f'<option value="{l}" lang="{l}"{" selected" if l == lang else ""} data-href="{e(NODES[current].path(l))}">{e(LANG_NAMES[l])}</option>' for l in LANGS)
    return f'''<nav class="navbar navbar--site" aria-label="{e(ui(lang, 'Main menu'))}">
  <div class="container navbar-inner">
    <button class="nav-burger" type="button" aria-expanded="false" aria-controls="site-menu" aria-label="{e(ui(lang, 'Menu'))}">{icon('menu')}</button>
    <ul class="nav-links site-menu" id="site-menu">
      {menu_items(lang, current)}
    </ul>
    <div class="nav-tools">
      <label class="lang-pick" data-no-i18n>
        <span class="sr-only">{e(ui(lang, 'Language'))}</span>
        {icon('globe')}
        <select id="lang-select" class="lang-nav">{opts}</select>
      </label>
      {search_form(lang)}
    </div>
  </div>
</nav>
''' + mtab(lang, current)


# ---------------------------------------------------------------- phone bottom tab bar (same 5 tabs + "More" sheet as the homepage, main.js)
MT_WORDS = {
    'more':  {'en': 'More', 'de': 'Mehr', 'pt': 'Mais', 'es': 'Más', 'fr': 'Plus', 'it': 'Altro', 'ru': 'Ещё', 'ko': '더보기', 'ja': 'その他', 'ar': 'المزيد', 'th': 'เพิ่มเติม', 'vi': 'Thêm', 'tr': 'Daha fazla', 'nl': 'Meer', 'id': 'Lainnya', 'he': 'עוד', 'hi': 'और'},
    'lang':  {'en': 'Language', 'de': 'Sprache', 'pt': 'Idioma', 'es': 'Idioma', 'fr': 'Langue', 'it': 'Lingua', 'ru': 'Язык', 'ko': '언어', 'ja': '言語', 'ar': 'اللغة', 'th': 'ภาษา', 'vi': 'Ngôn ngữ', 'tr': 'Dil', 'nl': 'Taal', 'id': 'Bahasa', 'he': 'שפה', 'hi': 'भाषा'},
    'close': {'en': 'Close', 'de': 'Schließen', 'pt': 'Fechar', 'es': 'Cerrar', 'fr': 'Fermer', 'it': 'Chiudi', 'ru': 'Закрыть', 'ko': '닫기', 'ja': '閉じる', 'ar': 'إغلاق', 'th': 'ปิด', 'vi': 'Đóng', 'tr': 'Kapat', 'nl': 'Sluiten', 'id': 'Tutup', 'he': 'סגור', 'hi': 'बंद करें'},
}
MT_IC = {
    'home': '<path d="M3.5 10.5 12 4l8.5 6.5"/><path d="M5.5 9v10.5h4.5v-6h4v6h4.5V9"/>',
    'box':  '<path d="m12 3.5 8 4v9l-8 4-8-4v-9z"/><path d="m4 7.5 8 4 8-4M12 11.5v9"/>',
    'org':  '<path d="M4 20.5V8l6-3.5V20.5M10 20.5V10l10 3.5v7"/><path d="M2.5 20.5h19M6.5 10h1M6.5 13.5h1M6.5 17h1M14 15h1.5M14 18h1.5"/>',
    'cert': '<circle cx="12" cy="9.5" r="5.5"/><path d="m9 14.5-1.5 6 4.5-2.5 4.5 2.5-1.5-6"/><path d="m9.8 9.6 1.5 1.5 3-3"/>',
    'more': '<rect x="4" y="4" width="6.5" height="6.5" rx="1.6"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.6"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.6"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.6"/>',
    'mold': '<rect x="3.5" y="4" width="17" height="6" rx="1.5"/><rect x="3.5" y="14" width="17" height="6" rx="1.5"/><path d="M8 10v4M16 10v4M12 7h0M12 17h0"/>',
    'news': '<rect x="3.5" y="4.5" width="17" height="15" rx="2"/><path d="M7 8.5h10M7 12h10M7 15.5h6"/>',
    'job':  '<rect x="3.5" y="7.5" width="17" height="12" rx="2"/><path d="M9 7.5V5.5a1.5 1.5 0 0 1 1.5-1.5h3A1.5 1.5 0 0 1 15 5.5v2M3.5 12.5h17"/>',
    'help': '<circle cx="12" cy="12" r="8.5"/><path d="M9.6 9.4a2.5 2.5 0 0 1 4.8.9c0 1.7-2.4 2.2-2.4 3.7M12 17h0"/>',
    'mail': '<rect x="3.5" y="5.5" width="17" height="13" rx="2"/><path d="m4.5 7 7.5 6 7.5-6"/>',
    'chev': '<path d="m9.5 6 6 6-6 6"/>',
    'x':    '<path d="M6 6l12 12M18 6 6 18"/>',
}


def mt_svg(k, cls='mt-ic'):
    return f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true">{MT_IC[k]}</svg>'


def mt_root(nid):
    n = NODES.get(nid)
    while n and n.parent and n.parent in NODES:
        n = NODES[n.parent]
    return n.id if n else nid


def mtab(lang, current):
    """Phone tab bar + "More" sheet for generated pages; looks like the homepage one (styles.css .mtab/.msheet), JS in site.js."""
    root = mt_root(current)
    on = {'products': 'products', 'about': 'company'}.get(root, 'more')
    hp = home_path(lang)
    cur = ' aria-current="true"'
    tabs = [('home', 'home', hp, ui(lang, 'Home')),
            ('products', 'box', NODES['products'].path(lang), ui(lang, 'Products')),
            ('company', 'org', NODES['about'].path(lang), ui(lang, 'Company profile')),
            ('certificates', 'cert', hp + '#certificates', ui(lang, 'Certificates'))]
    items = ''.join(f'<a class="mtab-i{" is-on" if k == on else ""}" href="{e(href)}" data-k="{k}"{cur if k == on else ""}>'
                    f'{mt_svg(ic)}<span class="mtab-t">{e(lab)}</span></a>' for k, ic, href, lab in tabs)
    more = MT_WORDS['more'].get(lang, 'More')
    items += (f'<button class="mtab-i{" is-on" if on == "more" else ""}" type="button" data-k="more" aria-haspopup="dialog" '
              f'aria-expanded="false" aria-controls="msheet">{mt_svg("more")}<span class="mtab-t">{e(more)}</span></button>')
    links = [('services', 'mold', ui(lang, 'OEM services')), ('news', 'news', ui(lang, 'News')), ('careers', 'job', ui(lang, 'Careers')),
             ('support', 'help', ui(lang, 'Customer support')), ('contact', 'mail', ui(lang, 'Contact'))]
    pg = ' aria-current="page"'
    lis = ''.join(f'<li><a href="{e(NODES[nid].path(lang))}"{pg if root == nid else ""}>'
                  f'<span class="msheet-ic">{mt_svg(ic)}</span><span class="msheet-t">{e(lab)}</span>{mt_svg("chev", "msheet-chev")}</a></li>'
                  for nid, ic, lab in links)
    langs = ''.join(f'<li><button type="button" role="option" data-v="{l}" lang="{l}" aria-selected="{"true" if l == lang else "false"}">'
                    f'<span class="msheet-code">{l.upper()}</span><span class="msheet-ln">{e(LANG_NAMES[l])}</span></button></li>' for l in LANGS)
    return (f'<nav class="mtab" aria-label="{e(ui(lang, "Menu"))}">{items}</nav>\n'
            f'<div class="msheet" id="msheet" hidden>\n'
            f'  <div class="msheet-bg" data-close></div>\n'
            f'  <div class="msheet-panel" role="dialog" aria-modal="true" aria-labelledby="msheet-title" tabindex="-1">\n'
            f'    <div class="msheet-grab" aria-hidden="true"></div>\n'
            f'    <div class="msheet-head"><h2 class="msheet-title" id="msheet-title">{e(more)}</h2>'
            f'<button class="msheet-x" type="button" data-close aria-label="{e(MT_WORDS["close"].get(lang, "Close"))}">{mt_svg("x")}</button></div>\n'
            f'    <ul class="msheet-list">{lis}</ul>\n'
            f'    <div class="msheet-cta"><a class="btn-contact" href="mailto:{EMAIL}">{icon("mail")}{e(ui(lang, "Request a Quote"))}</a>'
            f'<a class="btn-chat" href="{WHATSAPP}" target="_blank" rel="noopener">{icon("chat")}{e(ui(lang, "Chat now"))}</a></div>\n'
            f'    <h3 class="msheet-sub">{e(MT_WORDS["lang"].get(lang, "Language"))}</h3>\n'
            f'    <ul class="msheet-langs" role="listbox">{langs}</ul>\n'
            f'  </div>\n</div>\n')

# ---------------------------------------------------------------- site search (assets/js/search.js + assets/css/search.css)
# One small JSON index per language (assets/search/<lang>.json), fetched the first time the search opens. Every entry carries
# its name in the page language plus Vietnamese/English names and spec values as keywords, so any of them finds it.
SEARCH_KEYS = ['ph', 'recent', 'clear_all', 'remove', 'popular', 'lines', 'sugg', 'prods', 'all', 'none', 'tip', 'ask', 'close',
               'results', 'near', 'pages', 'items', 'search', 'clearq']
SEARCH_WORDS = {
    'en': ['What are you looking for?', 'Recent searches', 'Clear all', 'Remove', 'Popular searches', 'Product lines', 'Did you mean',
           'Suggested products', 'See all {n} results', 'No products found for “{q}”',
           'Check the spelling or try a shorter keyword. We also make products to your design.', 'Ask our sales team', 'Close',
           'Results for “{q}”', 'Close matches', 'Pages', '{n} products', 'Search', 'Clear search'],
    'vi': ['Bạn cần tìm gì?', 'Đã tìm gần đây', 'Xóa tất cả', 'Xóa', 'Tìm kiếm phổ biến', 'Dòng sản phẩm', 'Có phải bạn tìm',
           'Sản phẩm gợi ý', 'Xem tất cả {n} kết quả', 'Không tìm thấy sản phẩm cho “{q}”',
           'Kiểm tra lại chính tả hoặc thử từ khóa ngắn hơn. Hòa An cũng sản xuất theo thiết kế của bạn.', 'Hỏi bộ phận kinh doanh', 'Đóng',
           'Kết quả cho “{q}”', 'Kết quả gần đúng', 'Trang', '{n} sản phẩm', 'Tìm kiếm', 'Xóa từ khóa'],
    'de': ['Wonach suchen Sie?', 'Letzte Suchen', 'Alle löschen', 'Entfernen', 'Beliebte Suchen', 'Produktlinien', 'Meinten Sie',
           'Empfohlene Produkte', 'Alle {n} Ergebnisse anzeigen', 'Keine Produkte für „{q}“ gefunden',
           'Prüfen Sie die Schreibweise oder versuchen Sie ein kürzeres Suchwort. Wir fertigen auch nach Ihrem Design.', 'Vertrieb fragen', 'Schließen',
           'Ergebnisse für „{q}“', 'Ähnliche Treffer', 'Seiten', '{n} Produkte', 'Suchen', 'Suche löschen'],
    'pt': ['O que você procura?', 'Pesquisas recentes', 'Limpar tudo', 'Remover', 'Pesquisas populares', 'Linhas de produtos', 'Você quis dizer',
           'Produtos sugeridos', 'Ver todos os {n} resultados', 'Nenhum produto encontrado para “{q}”',
           'Verifique a ortografia ou tente uma palavra mais curta. Também fabricamos conforme o seu projeto.', 'Fale com vendas', 'Fechar',
           'Resultados para “{q}”', 'Resultados aproximados', 'Páginas', '{n} produtos', 'Pesquisar', 'Limpar pesquisa'],
    'es': ['¿Qué estás buscando?', 'Búsquedas recientes', 'Borrar todo', 'Quitar', 'Búsquedas populares', 'Líneas de productos', 'Quizás buscas',
           'Productos sugeridos', 'Ver los {n} resultados', 'No se encontraron productos para «{q}»',
           'Revisa la ortografía o prueba con una palabra más corta. También fabricamos según tu diseño.', 'Consultar a ventas', 'Cerrar',
           'Resultados para «{q}»', 'Resultados aproximados', 'Páginas', '{n} productos', 'Buscar', 'Borrar búsqueda'],
    'fr': ['Que recherchez-vous ?', 'Recherches récentes', 'Tout effacer', 'Supprimer', 'Recherches populaires', 'Gammes de produits', 'Vouliez-vous dire',
           'Produits suggérés', 'Voir les {n} résultats', 'Aucun produit trouvé pour « {q} »',
           'Vérifiez l’orthographe ou essayez un mot plus court. Nous fabriquons aussi selon votre design.', 'Contacter le service commercial', 'Fermer',
           'Résultats pour « {q} »', 'Résultats approchants', 'Pages', '{n} produits', 'Rechercher', 'Effacer la recherche'],
    'it': ['Cosa stai cercando?', 'Ricerche recenti', 'Cancella tutto', 'Rimuovi', 'Ricerche popolari', 'Linee di prodotto', 'Forse cercavi',
           'Prodotti suggeriti', 'Vedi tutti i {n} risultati', 'Nessun prodotto trovato per “{q}”',
           'Controlla l’ortografia o prova una parola più breve. Produciamo anche su tuo progetto.', 'Chiedi all’ufficio vendite', 'Chiudi',
           'Risultati per “{q}”', 'Risultati simili', 'Pagine', '{n} prodotti', 'Cerca', 'Cancella ricerca'],
    'ru': ['Что вы ищете?', 'Недавние запросы', 'Очистить всё', 'Удалить', 'Популярные запросы', 'Линейки продукции', 'Возможно, вы искали',
           'Рекомендуемые товары', 'Показать все результаты ({n})', 'По запросу «{q}» ничего не найдено',
           'Проверьте написание или попробуйте более короткий запрос. Мы также производим по вашему дизайну.', 'Связаться с отделом продаж', 'Закрыть',
           'Результаты по запросу «{q}»', 'Похожие результаты', 'Страницы', 'Товаров: {n}', 'Поиск', 'Очистить поиск'],
    'ko': ['무엇을 찾고 계신가요?', '최근 검색어', '전체 삭제', '삭제', '인기 검색어', '제품 라인', '이것을 찾으셨나요',
           '추천 제품', '결과 {n}개 모두 보기', '“{q}”에 대한 제품이 없습니다',
           '철자를 확인하거나 더 짧은 검색어를 사용해 보세요. 고객 디자인으로 맞춤 생산도 가능합니다.', '영업팀에 문의', '닫기',
           '“{q}” 검색 결과', '유사한 결과', '페이지', '제품 {n}개', '검색', '검색어 지우기'],
    'ja': ['何をお探しですか？', '最近の検索', 'すべて削除', '削除', '人気の検索', '製品ライン', 'もしかして',
           'おすすめ製品', '{n}件の結果をすべて見る', '「{q}」に一致する製品はありません',
           'つづりを確認するか、短いキーワードでお試しください。お客様のデザインでの製造も承ります。', '営業に問い合わせる', '閉じる',
           '「{q}」の検索結果', '近い結果', 'ページ', '{n}製品', '検索', '検索をクリア'],
    'ar': ['عمّ تبحث؟', 'عمليات البحث الأخيرة', 'مسح الكل', 'إزالة', 'عمليات البحث الشائعة', 'خطوط المنتجات', 'هل تقصد',
           'منتجات مقترحة', 'عرض جميع النتائج ({n})', 'لا توجد منتجات تطابق «{q}»',
           'تحقق من الإملاء أو جرّب كلمة أقصر. نصنع أيضاً حسب تصميمك.', 'اسأل فريق المبيعات', 'إغلاق',
           'نتائج البحث عن «{q}»', 'نتائج مقاربة', 'الصفحات', '{n} منتج', 'بحث', 'مسح البحث'],
    'th': ['คุณกำลังมองหาอะไร?', 'การค้นหาล่าสุด', 'ล้างทั้งหมด', 'ลบ', 'คำค้นหายอดนิยม', 'กลุ่มผลิตภัณฑ์', 'คุณหมายถึง',
           'สินค้าแนะนำ', 'ดูผลลัพธ์ทั้งหมด {n} รายการ', 'ไม่พบสินค้าสำหรับ “{q}”',
           'ตรวจสอบการสะกดหรือลองใช้คำที่สั้นลง เรายังผลิตตามแบบของคุณได้ด้วย', 'สอบถามฝ่ายขาย', 'ปิด',
           'ผลการค้นหา “{q}”', 'ผลลัพธ์ที่ใกล้เคียง', 'หน้า', '{n} รายการ', 'ค้นหา', 'ล้างคำค้นหา'],
    'tr': ['Ne arıyorsunuz?', 'Son aramalar', 'Tümünü temizle', 'Kaldır', 'Popüler aramalar', 'Ürün grupları', 'Bunu mu demek istediniz',
           'Önerilen ürünler', '{n} sonucun tümünü gör', '“{q}” için ürün bulunamadı',
           'Yazımı kontrol edin veya daha kısa bir kelime deneyin. Tasarımınıza göre de üretim yapıyoruz.', 'Satış ekibine sorun', 'Kapat',
           '“{q}” için sonuçlar', 'Yakın sonuçlar', 'Sayfalar', '{n} ürün', 'Ara', 'Aramayı temizle'],
    'nl': ['Waar bent u naar op zoek?', 'Recente zoekopdrachten', 'Alles wissen', 'Verwijderen', 'Populaire zoekopdrachten', 'Productlijnen', 'Bedoelde u',
           'Voorgestelde producten', 'Alle {n} resultaten bekijken', 'Geen producten gevonden voor ‘{q}’',
           'Controleer de spelling of probeer een korter zoekwoord. We produceren ook naar uw ontwerp.', 'Vraag het verkoopteam', 'Sluiten',
           'Resultaten voor ‘{q}’', 'Vergelijkbare resultaten', 'Pagina’s', '{n} producten', 'Zoeken', 'Zoekopdracht wissen'],
    'id': ['Apa yang Anda cari?', 'Pencarian terakhir', 'Hapus semua', 'Hapus', 'Pencarian populer', 'Lini produk', 'Apakah maksud Anda',
           'Produk yang disarankan', 'Lihat semua {n} hasil', 'Tidak ada produk untuk “{q}”',
           'Periksa ejaan atau coba kata kunci yang lebih pendek. Kami juga memproduksi sesuai desain Anda.', 'Tanya tim penjualan', 'Tutup',
           'Hasil untuk “{q}”', 'Hasil yang mirip', 'Halaman', '{n} produk', 'Cari', 'Hapus pencarian'],
    'he': ['מה אתם מחפשים?', 'חיפושים אחרונים', 'ניקוי הכול', 'הסרה', 'חיפושים פופולריים', 'קווי מוצרים', 'האם התכוונתם ל',
           'מוצרים מוצעים', 'הצגת כל {n} התוצאות', 'לא נמצאו מוצרים עבור „{q}”',
           'בדקו את האיות או נסו מילה קצרה יותר. אנחנו מייצרים גם לפי העיצוב שלכם.', 'פנייה לצוות המכירות', 'סגירה',
           'תוצאות עבור „{q}”', 'תוצאות דומות', 'עמודים', '{n} מוצרים', 'חיפוש', 'ניקוי החיפוש'],
    'hi': ['आप क्या खोज रहे हैं?', 'हाल की खोजें', 'सब हटाएँ', 'हटाएँ', 'लोकप्रिय खोजें', 'उत्पाद श्रृंखलाएँ', 'क्या आपका मतलब है',
           'सुझाए गए उत्पाद', 'सभी {n} परिणाम देखें', '“{q}” के लिए कोई उत्पाद नहीं मिला',
           'वर्तनी जाँचें या छोटा शब्द आज़माएँ। हम आपके डिज़ाइन के अनुसार भी निर्माण करते हैं।', 'बिक्री टीम से पूछें', 'बंद करें',
           '“{q}” के परिणाम', 'मिलते-जुलते परिणाम', 'पेज', '{n} उत्पाद', 'खोजें', 'खोज साफ़ करें'],
}


def sw(lang, key):
    return SEARCH_WORDS.get(lang, SEARCH_WORDS['en'])[SEARCH_KEYS.index(key)]


def search_form(lang):
    """The same search box as the homepage (styles.css .search); search.js turns a click on it into the search dialog."""
    ph = sw(lang, 'ph')
    return (f'<form class="search" role="search" action="{e(NODES["products"].path(lang))}" data-site-search>'
            f'<label class="sr-only" for="q">{e(sw(lang, "search"))}</label>'
            f'<svg class="search-ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4.5 4.5"/></svg>'
            f'<input id="q" name="q" type="search" placeholder="{e(ph)}" autocomplete="off" spellcheck="false" aria-haspopup="dialog"></form>')


def _kw(*vals):
    out, seen = [], set()
    for v in vals:
        for w in re.split(r'\s+', str(v or '').strip()):
            lw = w.lower()
            if w and lw not in seen:
                seen.add(lw)
                out.append(w)
    return ' '.join(out)


def _soft(lang, en):
    """Translation for keywords only: never reported as missing (search keywords are not visible text)."""
    if not en or lang == 'en':
        return en or ''
    return PAGE_DICT.get(lang, {}).get(en) or HOME_DICT.get(lang, {}).get(en) or en


def write_search_index():
    outdir = os.path.join(ROOT, 'assets', 'search')
    os.makedirs(outdir, exist_ok=True)
    tops = ['hat-nhua-nguyen-sinh', 'nhua-cong-nghiep', 'vo-thung-son', 'nhua-cong-nghiep-thiet-bi-chan-nuoi-xay-dung', 'vo-xo-dau-mo']
    content = [n for n in NODES.values() if n.kind == 'product']
    oem = [(c, q) for c, *_ in OEM_LINES_DEF for q in NODES['oem:' + c].data['items']]
    thumbs = {}

    def thumb_of(p):
        if p.id not in thumbs:
            im = first_image(p)
            thumbs[p.id] = menu_img(im['src']) if im else ''
        return thumbs[p.id]

    sizes = {}
    for lang in LANGS:
        items = []
        for p in content:
            par = NODES.get(p.parent)
            top = par
            while top and top.parent and NODES.get(top.parent) and NODES[top.parent].kind == 'category':
                top = NODES[top.parent]
            specs = p.data.get('specs') or []
            fv, _ = facets(p)
            kw = _kw(t('vi', p.title), t('en', p.title), p.data.get('model'),
                     *(t(l, sp.get('v')) for sp in specs for l in ('vi', 'en', lang)),
                     *(t(l, x.title) for x in (par, top) if x for l in ('vi', 'en')),
                     *(facet_label(lang, x) for x in fv if not x.startswith('feat:')),
                     *(facet_label('en', x) for x in fv if x.startswith(('mat:', 'brand:'))))
            items.append({'n': t(lang, p.title), 'u': p.path(lang), 'i': thumb_of(p), 'c': t(lang, par.short or par.title) if par else '',
                          'm': p.data.get('model') or '', 'k': kw})
        for c, q in oem:
            line = NODES['oem:' + c]
            key, typ = oem_facet(q)
            kw = _kw(q['name'], _soft('vi', q['name']), *q.get('chips') or [], *(_soft(l, x) for x in q.get('chips') or [] for l in ('vi', lang)),
                     *(v for _, v in q['specs']), *(_soft(l, v) for _, v in q['specs'] for l in ('vi', lang)),
                     t('vi', line.title), t('en', line.title), typ, _soft('vi', typ), _soft(lang, typ), q.get('color'), _soft('vi', q.get('color')))
            if q['id'] not in thumbs:
                thumbs[q['id']] = menu_img('/' + q['img'])
            items.append({'n': tr(lang, q['name']), 'u': f'/product.html?id={q["id"]}&lang={lang}', 'i': thumbs[q['id']],
                          'c': tr(lang, typ), 'm': '', 'k': kw})
        groups = []   # product lines and categories ("Did you mean" rows + the empty-state tiles)
        for n in NODES.values():
            if n.kind not in ('category', 'oemline'):
                continue
            cnt = len(n.data['items']) if n.kind == 'oemline' else len(products_in(n.id))
            if n.kind == 'oemline':
                im = menu_img('/' + n.data['items'][0]['img'])
                name = t(lang, n.title)
            else:
                im = node_thumb(n.id) or ''
                old = n.id.split(':', 1)[1]
                name = cat_label(lang, old)
            groups.append({'n': name, 'u': n.path(lang), 'i': im, 'c': cnt, 'top': int(n.parent == 'products'),
                           'k': _kw(t('vi', n.title), t('en', n.title), name, t(lang, n.short) if n.short else '')})
        pages = []
        for nid in ('about', 'services', 'page:gia-cong-san-xuat-nhua', 'page:san-pham-oem', 'page:thiet-ke-che-tao-khuon-mau',
                    'page:thong-diep-ceo', 'page:su-menh-tam-nhin', 'page:lich-su-hinh-thanh', 'page:ho-so-nang-luc',
                    'news', 'careers', 'support', 'contact'):
            n = NODES[nid]
            name = t(lang, n.short or n.title)
            pages.append({'n': name, 'u': n.path(lang), 'k': _kw(t('vi', n.title), t('en', n.title), name)})
        hp = home_path(lang)
        for anchor, en in (('certificates', 'Certificates'), ('factory-tour', 'Factory tour'), ('faq', 'FAQ')):
            pages.append({'n': ui(lang, en) if en != 'FAQ' else 'FAQ', 'u': hp + '#' + anchor, 'k': _kw(en, ui('vi', en))})
        pop = ['HDPE', 'PP', cat_label(lang, 'vo-thung-son'), cat_label(lang, 'khay-linh-kien'), t(lang, NODES['oem:garden'].title),
               cat_label(lang, 'vo-xo-dau-mo')]
        data = {'v': VERSION, 'lang': lang, 'hub': NODES['products'].path(lang), 'contact': NODES['contact'].path(lang),
                't': dict(zip(SEARCH_KEYS, SEARCH_WORDS.get(lang, SEARCH_WORDS['en']))) | {'price': ui(lang, 'Contact for price')},
                'pop': pop, 'groups': groups, 'pages': pages, 'items': items}
        s = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
        open(os.path.join(outdir, lang + '.json'), 'w', encoding='utf-8').write(s)
        sizes[lang] = len(s.encode())
    print('search index:', len(content) + len(oem), 'products;', 'bytes', min(sizes.values()), '-', max(sizes.values()))


# the homepage's section anchors: no longer in the menu, still used by its mobile tab bar and its search
HOME_SECTIONS = [('top', 'Home'), ('main-products', 'Products'), ('company', 'Company profile'), ('mold-shop', 'Mold shop'),
                 ('certificates', 'Certificates'), ('news', 'News'), ('careers', 'Careers'), ('contact', 'Contact')]


def write_home_menu():
    """Put the one main menu into index.html (English source, between <!-- site-menu --> markers) and its
    translations into every assets/i18n/<lang>.js (a marked Object.assign line, replaced on rerun)."""
    fp = os.path.join(ROOT, 'index.html')
    s = open(fp, encoding='utf-8').read()
    ul = ('<!-- site-menu:start (generated by tools/build.py: edit navbar there) -->\n    '
          f'<button class="nav-burger" type="button" aria-expanded="false" aria-controls="site-menu" aria-label="Menu">{icon("menu")}</button>\n    <ul class="nav-links site-menu" id="site-menu">'
          + menu_items('en', home=True) + '</ul>\n    <ul class="nav-sections" hidden>'
          + ''.join(f'<li><a href="#{a}">{l}</a></li>' for a, l in HOME_SECTIONS) + '</ul>\n    <!-- site-menu:end -->')
    if '<!-- site-menu:start' in s:
        s = re.sub(r'<!-- site-menu:start.*?<!-- site-menu:end -->', lambda m: ul, s, count=1, flags=re.S)
    else:
        i = s.index('<nav class="navbar"')
        a = s.index('<ul class="nav-links">', i)
        b = s.index('</ul>', a) + len('</ul>')
        s = s[:a] + ul + s[b:]
    s = s.replace('<nav class="navbar" aria-label="Store">', '<nav class="navbar navbar--site navbar--home" aria-label="Main menu">')
    fl = ('<!-- site-footer-links:start (generated by tools/build.py) --><div class="ft-links">' + footer_links('en', home=True)
          + '</div><!-- site-footer-links:end -->\n      ')
    if '<!-- site-footer-links:start' in s:
        s = re.sub(r'<!-- site-footer-links:start.*?<!-- site-footer-links:end -->\n\s*', lambda m: fl, s, count=1, flags=re.S)
    else:
        i = s.index('<footer')
        j = s.index('<div class="ft3-bottom">', i)
        s = s[:j] + fl + s[j:]
    ver = re.search(r'styles\.css\?v=([0-9a-z]+)', s).group(1)
    if 'assets/css/nav.css' not in s:
        s = s.replace(f'<link rel="stylesheet" href="assets/css/styles.css?v={ver}">',
                      f'<link rel="stylesheet" href="assets/css/styles.css?v={ver}">\n<link rel="stylesheet" href="assets/css/nav.css?v={ver}">', 1)
    if 'assets/js/nav.js' not in s:
        s = s.replace(f'<script src="assets/js/main.js?v={ver}" defer></script>',
                      f'<script src="assets/js/nav.js?v={ver}" defer></script>\n<script src="assets/js/main.js?v={ver}" defer></script>', 1)
    open(fp, 'w', encoding='utf-8').write(s)
    # translations: same markup per language, so text nodes line up one to one with the English copy
    texts = lambda h: [x.strip() for x in re.findall(r'>([^<>]+)<', h) if x.strip()]   # noqa: E731
    en = texts(menu_items('en', home=True) + footer_links('en', home=True))
    for lang in LANGS:
        if lang == 'en':
            continue
        tl = texts(menu_items(lang, home=True) + footer_links(lang, home=True))
        assert len(tl) == len(en), lang
        d = {html.unescape(a): html.unescape(b) for a, b in zip(en, tl) if a != b}
        d['View more'] = ui(lang, 'View more')      # homepage product sections: link to the line's list page
        jp = os.path.join(ROOT, 'assets', 'i18n', lang + '.js')
        js = open(jp, encoding='utf-8').read()
        js = re.sub(r'\n?/\*site-menu\*/[^\n]*', '', js)
        js = js.rstrip('\n') + '\n/*site-menu*/Object.assign(window.HA_I18N["' + lang + '"],' + json.dumps(d, ensure_ascii=False) + ');\n'
        open(jp, 'w', encoding='utf-8').write(js)


def footer_links(lang, home=False):
    cols = [
        (ui(lang, 'About us'), [NODES['about'].id] + NODES['about'].children),
        (ui(lang, 'Products'), ['cat:' + o for o in ['hat-nhua-nguyen-sinh', 'nhua-cong-nghiep', 'vo-thung-son',
                                                    'nhua-cong-nghiep-thiet-bi-chan-nuoi-xay-dung', 'vo-xo-dau-mo']]),
        (ui(lang, 'OEM product lines'), ['oem:' + c for c, _, _, _, _ in OEM_LINES_DEF]),
        (ui(lang, 'OEM services'), NODES['services'].children + ['news', 'careers', 'support', 'contact']),
    ]
    links = ''
    for h, ids in cols:
        lis = ''.join(f'<li>{menu_link(lang, i, cat_label(lang, i[4:]) if i.startswith("cat:") else None, home=home)}</li>' for i in ids)
        links += f'<div class="ftl-col"><p class="ftl-h">{e(h)}</p><ul>{lis}</ul></div>'
    return links


def footer(lang):
    links = footer_links(lang)
    return f'''<footer class="site-footer ft3" id="contact">
  <div class="ft3-visual"><img class="ft3-logo" src="/assets/img/logo.svg?v=3" width="706" height="601" alt="Hoa An Plastic" loading="lazy"></div>
  <div class="ft3-band">
    <div class="ft3-in">
      <p class="ft3-name">{e(tr(lang, 'HOA AN IMPORT EXPORT JOINT STOCK COMPANY', 'CÔNG TY CỔ PHẦN XUẤT NHẬP KHẨU HÒA AN'))}</p>
      <p class="ft3-tag">{e(ui(lang, 'OEM & ODM plastic injection molding · In-house tooling · Bac Ninh, Vietnam'))}</p>
      <ul class="ft3-contacts">
        <li><a class="ft3-c" href="{WHATSAPP}" target="_blank" rel="noopener"><span class="ft3-ic">{icon('phone')}</span><span class="ft3-tx"><span class="ft3-k">{e(ui(lang, 'Mobile / WhatsApp / WeChat'))}</span><span class="ft3-v" dir="ltr">{PHONE_DISPLAY}</span></span></a></li>
        <li><a class="ft3-c" href="mailto:{EMAIL}"><span class="ft3-ic">{icon('mail')}</span><span class="ft3-tx"><span class="ft3-k">{e(ui(lang, 'Email'))}</span><span class="ft3-v">{EMAIL}</span></span></a></li>
        <li><a class="ft3-c" href="{home_path(lang)}"><span class="ft3-ic">{icon('globe')}</span><span class="ft3-tx"><span class="ft3-k">{e(ui(lang, 'Website'))}</span><span class="ft3-v">hoaangroup.com</span></span></a></li>
      </ul>
      <div class="ft-links">{links}</div>
      <div class="ft3-bottom">
        <p>&copy; {date.today().year} Hoa An Import Export JSC. {e(ui(lang, 'All rights reserved.'))}</p>
        <nav aria-label="{e(ui(lang, 'Sitemap'))}"><a href="{home_path(lang)}">{e(ui(lang, 'Home'))}</a><a href="{e(NODES['products'].path(lang))}">{e(ui(lang, 'Products'))}</a><a href="{e(NODES['news'].path(lang))}">{e(ui(lang, 'News'))}</a><a href="{e(NODES['contact'].path(lang))}">{e(ui(lang, 'Contact'))}</a></nav>
      </div>
    </div>
  </div>
</footer>
<div class="lightbox" hidden data-t-close="{e(ui(lang, 'Close'))}" data-t-prev="{e(ui(lang, 'Previous'))}" data-t-next="{e(ui(lang, 'Next'))}"></div>
<script src="/assets/js/nav.js?v={VERSION}" defer></script>
<script src="/assets/js/search.js?v={VERSION}" defer></script>
<script src="/assets/js/site.js?v={VERSION}" defer></script>
</body>
</html>
'''


def crumbs(lang, node):
    chain = []
    n = node
    while n:
        chain.append(n)
        n = NODES.get(n.parent) if n.parent else None
    chain.reverse()
    items = [(ui(lang, 'Home'), SITE + home_path(lang), home_path(lang))] + [
        (cat_label(lang, c.id[4:]) if c.kind == 'category' else t(lang, c.title), c.url(lang), c.path(lang)) for c in chain]
    lis = ''
    for i, (label, _, path) in enumerate(items):
        last = i == len(items) - 1
        lis += f'<li>{"<span aria-current=" + chr(34) + "page" + chr(34) + ">" + e(label) + "</span>" if last else "<a href=" + chr(34) + e(path) + chr(34) + ">" + e(label) + "</a>"}</li>'
    ld = {'@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i + 1, 'name': label, 'item': url} for i, (label, url, _) in enumerate(items)]}
    return f'<nav class="crumbs" aria-label="{e(ui(lang, "Breadcrumb"))}"><ol>{lis}</ol></nav>', ld


def two_tone(title):
    """Homepage hero headline: first half of the words white, the rest red ("FROM TOOLING <red>TO MASS PRODUCTION</red>").
    Long titles (articles) and languages written without spaces stay one colour."""
    w = title.split()
    if not 2 <= len(w) <= 7:
        return e(title)
    k = max(1, len(w) // 2)
    while k < len(w) - 1 and w[k] in ('&', '–', '-', '/', '|'):
        k += 1
    return e(' '.join(w[:k])) + ' <span class="red">' + e(' '.join(w[k:])) + '</span>'


PLAIN_TITLE = {'about', 'services', 'page:san-pham-oem', 'page:thiet-ke-che-tao-khuon-mau'}   # one colour, white with navy rim (no red half)


def hero(lang, node, title, lead='', extra='', mono=False, plain=False):
    bc, ld = crumbs(lang, node)
    plain = plain or mono or node.id in PLAIN_TITLE or node.kind in ('support', 'contact')
    return f'''<section class="pg-hero">
  <div class="container pg-hero-in">
    <h1 class="pg-title{' pg-title--mono' if mono else ''}">{e(title) if plain else two_tone(title)}</h1>
    {f'<p class="pg-lead">{e(lead)}</p>' if lead else ''}
    {extra}
  </div>
</section>
<div class="container crumbs-bar">{bc}</div>
''', ld


def split_hero(lang, node, title, lead, facts, photos, actions=''):
    """Support / contact header: title, lead, a line of quick facts (icon + text, no cards) and buttons on the left,
    two real photos of customers at Hoa An on the right. facts: (lucide icon, html); photos: [(src, alt), (src, alt)]."""
    bc, ld = crumbs(lang, node)
    fx = ''.join(f'<li><span class="hs-ic">{lu(ic)}</span><span>{h}</span></li>' for ic, h in facts)
    pics = ''.join(f'<figure class="hs-{"main" if i == 0 else "sub"}"><img src="{e(src)}" width="{w}" height="{h}" alt="{e(alt)}"{"" if i == 0 else " loading=" + chr(34) + "lazy" + chr(34)}></figure>'
                   for i, (src, alt, w, h) in enumerate(photos))
    return f'''<section class="pg-hero pg-hero--split">
  <div class="container pg-hero-in">
    <div class="hs-text">
      <h1 class="pg-title">{e(title)}</h1>
      {f'<p class="pg-lead">{e(lead)}</p>' if lead else ''}
      <ul class="hs-facts">{fx}</ul>
      {actions}
    </div>
    <div class="hs-media">{pics}</div>
  </div>
</section>
<div class="container crumbs-bar">{bc}</div>
''', ld


ORG_LD = {'@type': 'Organization', '@id': SITE + '/#org', 'name': 'Hoa An Import Export JSC', 'alternateName': 'Hoa An Plastic',
          'url': SITE, 'logo': SITE + '/assets/img/logo.png', 'email': EMAIL, 'telephone': '+84347277288',
          'address': {'@type': 'PostalAddress', 'addressLocality': 'Bac Ninh', 'addressCountry': 'VN'}}


def graph(*items):
    return {'@context': 'https://schema.org', '@graph': [ORG_LD] + [i for i in items if i]}


def figure(lang, im, cls='', size='full', lazy=True, caption=True):
    w, h = img_dims(im['src'], size)
    cap = t(lang, im.get('caption')) if caption and im.get('caption') else ''
    full = img_src(im['src'])
    return (f'<figure class="{cls}"><img src="{e(img_src(im["src"], size))}" data-full="{e(full)}" width="{w}" height="{h}" '
            f'alt="{e(t(lang, im.get("alt")) or cap)}"{" loading=" + chr(34) + "lazy" + chr(34) if lazy else ""}>'
            + (f'<figcaption>{e(cap)}</figcaption>' if cap else '') + '</figure>')


def cta_band(lang, subject=''):
    mail = f'mailto:{EMAIL}' + (f'?subject={subject}' if subject else '')
    return f'''<section class="cta-band">
  <div class="container cta-band-in">
    <div class="cta-band-t"><h2>{e(ui(lang, 'Talk to our sales team'))}</h2><p>{e(ui(lang, 'Send us your drawing, sample or target quantity – we reply within one business day.'))}</p></div>
    <div class="cta-band-a"><a class="btn-primary btn-q" href="{e(mail)}">{icon('mail')}{e(ui(lang, 'Request a Quote'))}</a><a class="btn-outline btn-w" href="{WHATSAPP}" target="_blank" rel="noopener">{icon('chat')}{e(ui(lang, 'Chat now'))}</a></div>
  </div>
</section>
'''


def card(lang, node, sub=''):
    im = first_image(node)
    media = (f'<img src="{e(img_src(im["src"], "thumb"))}" width="{img_dims(im["src"], "thumb")[0]}" height="{img_dims(im["src"], "thumb")[1]}" alt="{e(t(lang, im.get("alt")) or t(lang, node.title))}" loading="lazy">'
             if im else f'<span class="card-ph">{icon("image")}</span>')
    label = cat_label(lang, node.id[4:]) if node.kind == 'category' else t(lang, node.title)
    return f'''<a class="pcard" href="{e(node.path(lang))}"><span class="pcard-media">{media}</span><span class="pcard-body"><span class="pcard-t">{e(label)}</span>{f'<span class="pcard-s">{e(sub)}</span>' if sub else ''}</span></a>'''


def sections_html(lang, sections, start_level=2):
    out = ''
    for s in sections or []:
        hd = t(lang, s.get('heading'))
        body = ''.join(f'<p>{e(t(lang, p))}</p>' for p in s.get('paragraphs', []) or [])
        if s.get('bullets'):
            body += '<ul class="ticks">' + ''.join(f'<li>{icon("check")}<span>{e(t(lang, b))}</span></li>' for b in s['bullets']) + '</ul>'
        imgs = s.get('images') or []
        gal = ''
        if imgs:
            gal = f'<div class="prose-gallery prose-gallery--{min(len(imgs), 3)}" data-lightbox="{e(hd or ui(lang, "Gallery"))}">' + ''.join(figure(lang, im) for im in imgs) + '</div>'
        out += f'<section class="prose-sec">{f"<h{start_level}>" + e(hd) + f"</h{start_level}>" if hd else ""}{body}{gal}</section>'
    return out


def page_shell(lang, node, title, desc, body, image=None, jsonld_items=()):
    return (head(lang, node, title, desc, image, graph(*jsonld_items)) + '<body class="inner">\n' + header(lang) + navbar(lang, node.id)
            + '<main id="top">\n' + body + '</main>\n' + footer(lang))


def seo(lang, data, fallback_title, fallback_desc=''):
    s = (data or {}).get('seo') or {}
    title = t(lang, s.get('title')) or (fallback_title + ' | Hoa An Plastic')
    desc = t(lang, s.get('description')) or fallback_desc
    return title, desc


# ---------------------------------------------------------------- page types
# icons of the product detail page: read from product.js so the generated pages and product.html stay identical
_PJS = open(os.path.join(ROOT, 'assets', 'js', 'product.js'), encoding='utf-8').read()
PDP_I = dict(re.findall(r"(\w+): '(<[^']*)'", _PJS[_PJS.index('var I = {'):_PJS.index('};', _PJS.index('var I = {'))]))


def pic(name, cls=''):
    return f'<svg{(" class=" + chr(34) + cls + chr(34)) if cls else ""} viewBox="0 0 24 24" aria-hidden="true">{PDP_I.get(name, "")}</svg>'


def render_product(lang, n):
    """Catalogue product page in the same layout as product.html (product.css + the shared behaviour in product.js):
    gallery, commitments, key specs, description / information tabs, FAQ, OEM steps | buy box, contact, related rail, sticky bar."""
    p = n.data
    name = t(lang, p['name'])
    imgs = p.get('images') or []
    cat = NODES[n.parent]
    top = cat
    while top.parent in NODES and NODES[top.parent].kind == 'category':
        top = NODES[top.parent]
    resin = top.id == 'cat:hat-nhua-nguyen-sinh'
    T = lambda en: e(tr(lang, en))
    subject = 'Quote: ' + p['name']['en']
    mail = lambda subj: f'mailto:{EMAIL}?subject=' + urllib.parse.quote(subj)
    specs = [(t(lang, x['k']), t(lang, x['v'])) for x in p.get('specs') or []]
    if p.get('model'):
        specs.insert(0, (ui(lang, 'Model'), p['model']))
    badge = t(lang, cat.short or cat.title)
    bc, bc_ld = crumbs(lang, n)

    h = f'<div class="container pdp-crumbs">{bc}</div>'
    h += (f'<div class="container pdp-head"><h1 class="pdp-title">{e(name)}</h1><div class="pdp-head-links"><span class="pdp-badge">{e(badge)}</span>'
          f'<a href="#specs" data-tab-open="info">{pic("list")}{T("Specifications")}</a>'
          f'<button type="button" class="pdp-share">{pic("share")}<span class="pdp-share-a">{T("Share")}</span><span class="pdp-share-b" hidden>{T("Link copied")}</span></button></div></div>')

    # ---------- left column
    gal = [(img_src(im['src']), t(lang, im.get('alt')) or name) for im in imgs] or [('', name)]
    L = (f'<section class="pdp-box pdp-gallery" aria-label="{e(name)}"><div class="pdp-stage"><div class="pdp-track" data-lightbox="{e(name)}">'
         + ''.join(f'<figure class="pdp-slide"{" aria-hidden=" + chr(34) + "true" + chr(34) if i else ""}>'
                   + (f'<img src="{e(src)}" data-full="{e(src)}" alt="{e(alt)}"{" loading=" + chr(34) + "lazy" + chr(34) if i else ""}>' if src
                      else f'<span class="card-ph">{icon("image")}<span>{e(ui(lang, "Photos coming soon"))}</span></span>') + '</figure>'
                   for i, (src, alt) in enumerate(gal)) + '</div>'
         + (f'<button type="button" class="pdp-nav prev" aria-label="{T("Previous image")}">{pic("chevl")}</button><button type="button" class="pdp-nav next" aria-label="{T("Next image")}">{pic("chevr")}</button>' if len(gal) > 1 else '')
         + f'<span class="pdp-count" data-no-i18n><b>1</b>/{len(gal)}</span></div>'
         + (('<div class="pdp-thumbs">' + ''.join(f'<button type="button" class="pdp-thumb"{" aria-current=" + chr(34) + "true" + chr(34) if i == 0 else ""} aria-label="{i + 1} / {len(gal)}" data-no-i18n>'
                                                 f'<img src="{e(img_src(im["src"], "thumb"))}" alt="" loading="lazy"></button>' for i, im in enumerate(imgs)) + '</div>') if len(imgs) > 1 else '')
         + '</section>')
    commits = ([('shield', 'Factory verified by SGS Group'), ('clock', 'Quote reply within one business day'), ('team', 'Original producer packaging'), ('list', 'TDS / MSDS on request')] if resin else
               [('mold', 'In-house tooling: mold design and fabrication under one roof'), ('shield', 'Factory verified by SGS Group'),
                ('team', 'One accountable team from mold to export packing'), ('clock', 'Quote reply within one business day')])
    L += f'<section class="pdp-box pdp-commit"><h2 class="pdp-h">{T("Hoa An commits")}</h2><ul>' + ''.join(f'<li>{pic(i_)}<span>{T(x)}</span></li>' for i_, x in commits) + '</ul></section>'
    if specs:
        L += (f'<section class="pdp-box pdp-specs" id="specs"><div class="pdp-h-row"><h2 class="pdp-h">{T("Specifications")}</h2><a href="#pdp-tabs" data-tab-open="info">{T("Full specifications")}{pic("chevr")}</a></div>'
              '<dl class="pdp-spec-grid">' + ''.join(f'<div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>' for k, v in specs[:6]) + '</dl></section>')
    desc = ''
    if not resin and imgs:
        desc += f'<div class="pdp-desc-hero"><p class="pdp-desc-kicker">{e(badge)}</p><p class="pdp-desc-title">{e(name)}</p><img src="{e(img_src(imgs[0]["src"]))}" alt="{e(name)}" loading="lazy"></div>'
    if p.get('summary'):
        desc += f'<p>{e(t(lang, p["summary"]))}</p>'
    if p.get('highlights'):
        desc += f'<h3>{T("Highlights")}</h3><ul class="pdp-ticks">' + ''.join(f'<li>{pic("check")}<span>{e(t(lang, x))}</span></li>' for x in p['highlights']) + '</ul>'
    if p.get('applications'):
        desc += f'<h3>{T("Applications")}</h3><ul class="pdp-ticks">' + ''.join(f'<li>{pic("check")}<span>{e(t(lang, x))}</span></li>' for x in p['applications']) + '</ul>'
    if cat.data and cat.data.get('intro'):
        desc += f'<p>{e(t(lang, cat.data["intro"]))}</p>'
    if not resin:
        desc += '<ul class="pdp-ticks">' + ''.join(f'<li>{pic("check")}<span>{T(x)}</span></li>' for x in [
            'Your colors, logo and packaging', 'Samples and trials before mass production', 'Product-specific quality plan, documented end to end', 'Export packing for container shipping']) + '</ul>'
    for im in imgs[1:6]:
        cap = t(lang, im.get('alt'))
        desc += f'<figure class="pdp-desc-fig"><img src="{e(img_src(im["src"]))}" alt="{e(cap or name)}" loading="lazy">' + (f'<figcaption>{e(cap)}</figcaption>' if cap else '') + '</figure>'
    rows = ''.join(f'<tr><th scope="row">{e(k)}</th><td>{e(v)}</td></tr>' for k, v in specs)
    L += (f'<section class="pdp-box pdp-tabs" id="pdp-tabs"><div class="pdp-tablist" role="tablist">'
          f'<button type="button" role="tab" id="tab-desc" aria-controls="panel-desc" aria-selected="true">{T("Description")}</button>'
          f'<button type="button" role="tab" id="tab-info" aria-controls="panel-info" aria-selected="false" tabindex="-1">{T("Product information")}</button></div>'
          f'<div class="pdp-panel pdp-desc is-clamped" role="tabpanel" id="panel-desc" aria-labelledby="tab-desc">{desc}'
          f'<button type="button" class="pdp-more" aria-expanded="false"><span class="pdp-more-a">{T("Show more")}</span><span class="pdp-more-b">{T("Show less")}</span>{pic("chevd")}</button></div>'
          f'<div class="pdp-panel" role="tabpanel" id="panel-info" aria-labelledby="tab-info" hidden><table class="pdp-table"><tbody>{rows}</tbody></table></div></section>')
    faq_ld = None
    if p.get('faq'):
        L += (f'<section class="pdp-box pdp-faq"><h2 class="pdp-h">{e(ui(lang, "Frequently asked questions"))}</h2><div class="faq-mini">' + ''.join(
            f'<details{" open" if i == 0 else ""}><summary>{e(t(lang, f["q"]))}{icon("chev")}</summary><p>{e(t(lang, f["a"]))}</p></details>' for i, f in enumerate(p['faq'])) + '</div></section>')
        faq_ld = {'@type': 'FAQPage', 'mainEntity': [{'@type': 'Question', 'name': t(lang, f['q']),
                                                       'acceptedAnswer': {'@type': 'Answer', 'text': t(lang, f['a'])}} for f in p['faq']]}
    if not resin:
        L += (f'<section class="pdp-box pdp-steps"><h2 class="pdp-h">{T("How an OEM order works")}</h2><ol>' + ''.join(
            f'<li><b data-no-i18n>{i + 1}</b><span>{T(x)}</span></li>' for i, x in enumerate(
                ['Send drawing, sample or photo', 'Quote and DFM review', 'Mold and samples', 'Mass production and QC', 'Export packing and shipping'])) + '</ol></section>')

    # ---------- right column (buy box)
    R = '<div class="pdp-box pdp-buy" id="pdp-buy">'
    if p.get('model'):
        R += f'<ul class="pdp-opts" aria-label="{e(ui(lang, "Model"))}"><li><span aria-current="true" data-no-i18n>{e(p["model"])}</span></li></ul>'
    R += (f'<div class="pdp-price"><span class="pdp-price-l">{T("Price")}</span><p class="pdp-price-v">{T("Contact for price")}</p><p class="pdp-price-n">'
          + T('Price depends on grade, quantity and delivery.' if resin else 'Price depends on quantity, colors and packaging.') + '</p></div>')
    if not resin:
        R += (f'<fieldset class="pdp-plans"><legend class="sr-only">{T("Choose a service")}</legend>'
              f'<label class="pdp-plan"><input type="radio" name="plan" value="OEM" checked><span class="pdp-plan-h"><b>{T("OEM – this design, your brand")}</b></span><span class="pdp-plan-d">{T("Your colors, logo and retail packaging on our existing mold.")}</span></label>'
              f'<label class="pdp-plan"><input type="radio" name="plan" value="ODM"><span class="pdp-plan-tag">{T("Recommended")}</span><span class="pdp-plan-h"><b>{T("ODM – new mold from your drawing")}</b></span><span class="pdp-plan-d">{T("Mold design, fabrication and trials in our own tool shop.")}</span></label></fieldset>')
    incl = (['Ask for current prices and availability', 'Original producer packaging', 'TDS / MSDS on request', 'Delivery from Bac Ninh, Vietnam'] if resin else
            ['Samples and trials before mass production', 'Your colors, logo and packaging', 'Product-specific quality plan, documented end to end', 'Export packing for container shipping'])
    R += f'<div class="pdp-incl"><p class="pdp-incl-h">{T("Every order includes")}</p><ol>' + ''.join(f'<li><b data-no-i18n>{i + 1}</b><span>{T(x)}</span></li>' for i, x in enumerate(incl)) + '</ol></div>'
    R += (f'<div class="pdp-cta"><a class="pdp-btn-q" href="{e(mail(subject + ("" if resin else " – OEM")))}"><b>{T("Request a Quote")}</b><span>{T("Reply within one business day")}</span></a>'
          f'<a class="pdp-btn-w" href="{WHATSAPP}" target="_blank" rel="noopener"><b>{pic("chat")}{T("Chat on WhatsApp")}</b><span data-no-i18n dir="ltr">{PHONE_DISPLAY}</span></a></div></div>')
    R += (f'<div class="pdp-box pdp-contact"><p class="pdp-h">{T("Talk to sales")}</p><ul>'
          f'<li>{pic("phone")}<span><small>{T("Mobile / WhatsApp / WeChat")}</small><a href="{WHATSAPP}" target="_blank" rel="noopener" data-no-i18n dir="ltr">{PHONE_DISPLAY}</a></span></li>'
          f'<li>{pic("mail")}<span><small>{T("Email")}</small><a href="mailto:{EMAIL}" data-no-i18n>{EMAIL}</a></span></li>'
          f'<li>{pic("pin")}<span><small>{T("Factory")}</small><a href="https://www.google.com/maps/search/?api=1&amp;query=Hoa+An+Plastic+Bac+Ninh+Vietnam" target="_blank" rel="noopener">{T("Bac Ninh, Vietnam")}</a></span></li>'
          f'</ul><a class="pdp-tour" href="{e(home_path(lang))}#factory-tour">{T("View factory tour")}{pic("chevr")}</a></div>')
    h += f'<div class="container pdp-grid"><div class="pdp-left">{L}</div><aside class="pdp-right">{R}</aside></div>'

    # ---------- related rail: the rest of the category
    sibs = [NODES[c] for c in cat.children if NODES[c].kind == 'product' and c != n.id] or [x for x in products_in(top.id) if x.id != n.id]
    if sibs:
        cards = ''.join(tcard(lang, x, facets(x)[0], None, i) for i, x in enumerate(sibs[:12]))
        h += (f'<section class="container pdp-box pdp-related"><div class="pdp-h-row"><h2 class="pdp-h">{T("More in this range")}</h2><a href="{e(cat.path(lang))}">{T("View all")}{pic("chevr")}</a></div>'
              f'<div class="pdp-rail"><div class="pdp-rail-track">{cards}</div>'
              f'<button type="button" class="pdp-rail-nav prev" aria-label="{e(ui(lang, "Previous"))}">{pic("chevl")}</button><button type="button" class="pdp-rail-nav next" aria-label="{e(ui(lang, "Next"))}">{pic("chevr")}</button></div></section>')
    thumb = img_src(imgs[0]['src'], 'thumb') if imgs else ''
    h += (f'<div class="pdp-bar" aria-hidden="true"><div class="container pdp-bar-in">' + (f'<img src="{e(thumb)}" alt="" width="48" height="48">' if thumb else '')
          + f'<p class="pdp-bar-t">{e(name)}</p><div class="pdp-bar-p"><span>{T("Price")}</span><b>{T("Contact for price")}</b></div>'
          f'<a class="pdp-bar-w" href="{WHATSAPP}" target="_blank" rel="noopener" tabindex="-1">{pic("chat")}<span>{T("Chat now")}</span></a>'
          f'<a class="pdp-bar-q" href="{e(mail(subject))}" tabindex="-1">{T("Request a Quote")}</a></div></div>')

    body = f'<div class="pdp pdp--static" data-pdp-static data-name="{e(p["name"]["en"])}">{h}</div>'
    title, desc_ = seo(lang, p, name, t(lang, p.get('summary')))
    prod_ld = {'@type': 'Product', 'name': name, 'description': t(lang, p.get('summary')), 'sku': p.get('model'),
               'brand': {'@type': 'Brand', 'name': 'Hoa An Plastic'}, 'manufacturer': {'@id': SITE + '/#org'},
               'image': [SITE + img_src(i['src']) if img_src(i['src']).startswith('/') else i['src'] for i in imgs[:5]],
               'category': cat_label(lang, cat.id[4:]), 'url': n.url(lang)}
    html_ = page_shell(lang, n, title, desc_, body, imgs[0] if imgs else None, [bc_ld, prod_ld, faq_ld])
    html_ = html_.replace('<link rel="stylesheet" href="/assets/css/pages.css', f'<link rel="stylesheet" href="/assets/css/product.css?v={VERSION}">\n<link rel="stylesheet" href="/assets/css/pages.css', 1)
    return html_.replace(f'<script src="/assets/js/site.js?v={VERSION}" defer></script>',
                         f'<script src="/assets/js/site.js?v={VERSION}" defer></script>\n<script src="/assets/js/product.js?v={VERSION}" defer></script>', 1)


# ---------------------------------------------------------------- product listing (category pages)
FEATS = [('lid', 'Lid', 'With lid'), ('wheels', 'Wheels', 'Castors'), ('stack', 'Stacking', 'Stackable'),
         ('handle', 'Handle', 'Handles'), ('print', 'Printing', 'Logo printing')]


def spec(p, key):
    for sp in p.data.get('specs') or []:
        if (sp.get('k') or {}).get('en') == key:
            return sp
    return None


def facets(p):
    """Language-neutral filter values of a product, plus a number for size sorting (capacity in L or length in mm)."""
    f, num = [], None
    par = NODES.get(p.parent)
    if par and par.kind == 'category' and par.parent and NODES[par.parent].kind == 'category':
        f.append('cat:' + par.id.split(':', 1)[1])
    pr = spec(p, 'Producer')
    if pr:
        name = pr['v']['en']
        m = re.search(r'\(([^)]+)\)', name)
        f.append('brand:' + slugify(m.group(1) if m else name))
    mt = ' '.join(x['v']['en'] for x in (spec(p, 'Material'), spec(p, 'Grade')) if x).upper()
    for fam in ('HDPE', 'LDPE', 'ABS', 'PC', 'PP'):
        if re.search(r'(?<![A-Z])' + fam + r'(?![A-Z])', mt) or (fam == 'PP' and ('HOPP' in mt or 'PP CO' in mt)):
            f.append('mat:' + fam.lower())
            break
    od = spec(p, 'Outer dimensions')
    if od:
        m = re.match(r'\s*(\d+)', od['v']['en'])
        if m:
            num = int(m.group(1))
            f.append('size:' + ('s' if num < 400 else 'm' if num <= 550 else 'l'))
    cp = spec(p, 'Capacity')
    if cp:
        m = re.match(r'\s*([\d.]+)\s*L', cp['v']['en'])
        if m:
            num = float(m.group(1))
            f.append('cap:' + ('1' if num <= 5 else '2' if num < 18 else '3'))
    for code, key, _ in FEATS:
        if spec(p, key):
            f.append('feat:' + code)
    return f, num


BRAND_NAME = {'tairipro': 'Formosa', 'sabic': 'SABIC', 'lotte': 'Lotte Chemical', 'hanwha': 'Hanwha'}
BRAND_LOGO = {'sabic': 'sabic.svg', 'lotte': 'lotte.svg', 'ineos': 'ineos.svg', 'hanwha': 'hanwha.svg'}   # Wikimedia Commons (official logos)


def facet_label(lang, val):
    g, v = val.split(':', 1)
    if val in FACET_TEXT:
        return tr(lang, FACET_TEXT[val])
    if g == 'line':
        return t(lang, NODES['oem:' + v[4:]].title) if v.startswith('oem-') else cat_label(lang, v)
    if g == 'cat':
        n = NODES['cat:' + v]
        return t(lang, n.short or n.title)
    if g == 'brand' and v in BRAND_NAME:
        return BRAND_NAME[v]
    if g == 'brand':
        for prod in NODES.values():
            sp = prod.kind == 'product' and spec(prod, 'Producer')
            if sp:
                name = sp['v']['en']
                m = re.search(r'\(([^)]+)\)', name)
                if slugify(m.group(1) if m else name) == v:
                    return m.group(1) if m else name
        return v
    if g == 'mat':
        return v.upper()
    if g == 'size':
        return ui(lang, {'s': 'Length under 400 mm', 'm': 'Length 400–550 mm', 'l': 'Length over 550 mm'}[v])
    if g == 'cap':
        return ui(lang, {'1': 'Up to 5 L', '2': '10–15 L', '3': '18 L and up'}[v])
    if g == 'feat':
        return ui(lang, next(lbl for c, _, lbl in FEATS if c == v))
    return v


FACET_TEXT = {}   # facet value -> English label (OEM lines)
# filter groups whose options are things you recognise by sight (photo tiles); specs, sizes, uses and features stay text chips
PHOTO_FACETS = ('line', 'type', 'cat')
FACET_GROUPS = [('line', 'Product line'), ('type', 'Product type'), ('use', 'Application'), ('cat', 'Category'), ('brand', 'Producer'), ('mat', 'Material'), ('size', 'Size'), ('cap', 'Capacity'), ('feat', 'Features')]


def tcard(lang, p, fvals, num, i, show_badge=True):
    """The homepage product card (.tcard, styles.css "Product card v4") for a generated product page."""
    d = p.data
    name = t(lang, p.title)
    im = first_image(p)
    media = (f'<img class="tcard-img" src="{e(img_src(im["src"], "thumb"))}" width="400" height="400" alt="{e(t(lang, im.get("alt")) or name)}" loading="lazy">'
             if im else f'<span class="card-ph">{icon("image")}</span>')
    par = NODES.get(p.parent)
    badge = t(lang, par.short or par.title) if par and show_badge else ''
    chips = []
    for key in ('Capacity', 'Outer dimensions', 'Grade'):
        sp = spec(p, key)
        if sp:
            chips.append(t(lang, sp['v']))
    mat = next((x.split(':')[1].upper() for x in fvals if x.startswith('mat:')), '')
    if mat and not any(mat in c for c in chips):
        chips.append(mat)
    feats = [facet_label(lang, x) for x in fvals if x.startswith('feat:') and x != 'feat:print'][:1]
    chips = (chips + feats)[:3]
    chips_html = ('<ul class="tcard-chips">' + ''.join(f'<li>{e(c)}</li>' for c in chips) + '</ul>') if chips else ''
    sub = (ui(lang, 'Model') + ': ' + d['model']) if d.get('model') else ''
    subj = 'Quote: ' + t('en', p.title)
    return (f'<article class="tcard" data-f="{e(" ".join(fvals))}" data-n="{e(name)}" data-i="{i}"{f" data-num={chr(34)}{num}{chr(34)}" if num is not None else ""}>'
            f'<a class="tcard-media" href="{e(p.path(lang))}" tabindex="-1" aria-hidden="true">{media}</a><div class="tcard-body">'
            + (f'<span class="tcard-badge">{e(badge)}</span>' if badge else '')
            + f'<h3 class="tcard-t"><a href="{e(p.path(lang))}">{e(name)}</a></h3>{chips_html}'
            f'<p class="tcard-price">{e(ui(lang, "Contact for price"))}</p>' + (f'<p class="tcard-sub" data-no-i18n>{e(sub)}</p>' if sub else '')
            + f'<div class="tcard-foot"><span class="tcard-cert">{CRED_CK}{e(ui(lang, "SGS-verified factory"))}</span>'
            f'<a class="tcard-q" href="mailto:{EMAIL}?subject={subj.replace(" ", "%20")}">{icon("plus")}{e(ui(lang, "Get a quote"))}</a></div></div></article>')


def product_list(lang, items, cover=False, prebuilt=None, quick_group=None):
    """prebuilt: [(card html, facet values, number)] for lists that are not content products (OEM lines)."""
    if prebuilt is not None:
        rows = [(None, f, num) for _, f, num in prebuilt]
        card_list = [h for h, _, _ in prebuilt]
    else:
        rows = [(p,) + facets(p) for p in items]
        multi = len({p.parent for p in items}) > 1          # badge = sub-category, only useful when the list mixes them
        card_list = [tcard(lang, p, f, num, i, multi) for i, (p, f, num) in enumerate(rows)]
    cards = ''.join(card_list)
    # a photo for every filter value: the first product that has it (128 px menu copy, like the mega menu tiles)
    opt_img = {}
    for (_, f, _), h_ in zip(rows, card_list):
        m = re.search(r'<img[^>]+src="([^"]+)"', h_)
        if m:
            for v in f:
                opt_img.setdefault(v, m.group(1))
    vals = {}
    for _, f, _ in rows:
        for v in f:
            vals.setdefault(v.split(':')[0], []).append(v)
    groups = []
    for g, label in FACET_GROUPS:
        vs = vals.get(g, [])
        uniq = list(dict.fromkeys(vs))
        if g == 'feat':
            uniq = [v for v in uniq if vs.count(v) < len(rows)]   # a feature every product has filters nothing
            if not uniq:
                continue
        elif len(uniq) < 2:
            continue
        order = {'s': 0, 'm': 1, 'l': 2, '1': 0, '2': 1, '3': 2}
        uniq.sort(key=lambda v: (order.get(v.split(':')[1], 9), [c for c, _, _ in FEATS].index(v.split(':')[1]) if g == 'feat' else 0) if g in ('size', 'cap', 'feat') else 0)
        groups.append((g, label, uniq))
    def opt_tile(v):
        g, k = v.split(':', 1)
        if g == 'brand' and k in BRAND_LOGO:
            ph = f'<span class="pl-opt-ph pl-opt-ph--logo"><img src="/assets/img/brands/{BRAND_LOGO[k]}" alt="" width="88" height="28" loading="lazy"></span>'
        elif g == 'brand':                                   # no logo file: the name as a wordmark, same tile as the logos
            ph = f'<span class="pl-opt-ph pl-opt-ph--logo pl-opt-ph--word" aria-hidden="true">{e(facet_label(lang, v))}</span>'
        elif g in PHOTO_FACETS and opt_img.get(v):
            ph = f'<span class="pl-opt-ph"><img src="{e(menu_img(opt_img[v]))}" alt="" width="64" height="64" loading="lazy"></span>'
        else:
            ph = ''
        return (f'<button class="pl-opt{" pl-opt--tile" if ph else ""}" type="button" data-f="{e(v)}" aria-pressed="false">{ph}'
                f'<span class="pl-opt-l">{e(facet_label(lang, v))}</span></button>')
    opts = lambda vs, cls: ''.join(opt_tile(v) for v in vs)  # noqa: E731
    quick = next(((g, vs) for g, _, vs in groups if (g == quick_group if quick_group else g != 'feat')), None)
    if quick and quick[0] == 'brand':                     # producers with a logo first
        quick = (quick[0], sorted(quick[1], key=lambda v: v.split(':', 1)[1] not in BRAND_LOGO))

    def chip(v):
        g, k = v.split(':', 1)
        name = e(facet_label(lang, v))
        if g == 'brand' and k in BRAND_LOGO:
            return (f'<button class="pl-chip pl-chip--logo" type="button" data-f="{e(v)}" aria-pressed="false" title="{name}">'
                    f'<img src="/assets/img/brands/{BRAND_LOGO[k]}" alt="" width="88" height="28"><span class="pl-chip-name">{name}</span></button>')
        if g == 'brand':
            return f'<button class="pl-chip pl-chip--brand" type="button" data-f="{e(v)}" aria-pressed="false">{name}</button>'
        return f'<button class="pl-chip" type="button" data-f="{e(v)}" aria-pressed="false">{name}</button>'
    panel = ''.join(f'<fieldset class="pl-group"><legend>{e(ui(lang, label))}</legend><div class="pl-opts">{opts(vs, "pl-opt")}</div></fieldset>' for g, label, vs in groups)
    has_num = sum(1 for r in rows if r[2] is not None) >= max(2, len(rows) // 2)
    sorts = [('featured', 'Featured'), ('name', 'Name A–Z')] + ([('asc', 'Small to large'), ('desc', 'Large to small')] if has_num else [])
    T = lambda k: e(ui(lang, k))   # noqa: E731
    bar = ''
    if groups:
        bar = (f'<div class="pl-bar"><button class="pl-filter" type="button" aria-expanded="false" aria-controls="pl-panel">{icon("filter")}<span>{T("Filter")}</span><b class="pl-badge" hidden></b></button>'
               + (f'<div class="pl-quick">{"".join(chip(v) for v in quick[1])}</div>' if quick else '') + '</div>'
               f'<div class="pl-panel" id="pl-panel" role="dialog" aria-label="{T("All filters")}" hidden><div class="pl-panel-h"><h2>{T("All filters")}</h2>'
               f'<button class="pl-close" type="button">{icon("x")}<span>{T("Close")}</span></button></div><div class="pl-panel-b">{panel}</div>'
               f'<div class="pl-panel-f"><button class="pl-reset" type="button">{T("Clear")}</button><button class="pl-apply" type="button"></button></div></div>'
               '<div class="pl-backdrop" hidden></div>')
    sort_html = (f'<div class="pl-sort"><span class="pl-sort-l">{T("Sort by:")}</span>'
                 + ''.join(f'<button type="button" data-sort="{k}" aria-pressed="{"true" if k == "featured" else "false"}">{T(l)}</button>' for k, l in sorts)
                 + f'<span class="pl-total"></span></div><div class="pl-active" hidden></div>')
    return (f'<div class="plist{" plist--cover" if cover else ""}" data-plist data-size="15" data-t-results="{T("Show {n} results")}" data-t-more="{T("Show {n} more products")}" '
            f'data-t-total="{T("{n} products")}" data-t-clear="{T("Clear all")}" data-t-remove="{T("Remove filter")}">{bar}{sort_html}'
            f'<div class="tgrid">{cards}</div><p class="pl-empty" hidden>{T("No products match these filters.")}</p>'
            f'<div class="pl-more" hidden><button class="btn-outline btn-w pl-more-btn" type="button"></button></div></div>')


# ---------------------------------------------------------------- list-page banners = the homepage category banners
HOME_BANNER_OF = {'oem:garden': 'garden-hoses', 'oem:construction': 'construction-tools', 'oem:packaging': 'packaging-household',
                  'oem:automotive': 'automotive-electronics', 'cat:hat-nhua-nguyen-sinh': 'plastic-resin'}


def _home_banner_src(sec_id):
    src = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    m = re.search(r'<section class="category[^"]*" id="' + sec_id + r'".*?\n    (<div class="cat-hero.*?)\n    </div>\n    <div class="product-grid', src, re.S)
    return (m.group(1) + '\n    </div>') if m else ''


def _banner_tr(lang, html_):
    """Translate a homepage banner for a static page (homepage text is English, translated in the browser there)."""
    def title(m):
        key = html.unescape(re.sub(r'\s*<br>\s*', '\n', m.group(1))).strip()
        return '<h1 class="cat-title">' + e(tr(lang, key)).replace('\n', ' <br>') + '</h1>'   # space: some banners hide the <br>
    html_ = re.sub(r'<h2 class="cat-title">(.*?)</h2>', title, html_, flags=re.S)
    html_ = re.sub(r'<a class="cat-btn" href="[^"]*"[^>]*>(.*?)</a>',
                   lambda m: f'<a class="cat-btn" href="#list">{e(tr(lang, html.unescape(m.group(1))))}</a>', html_)
    html_ = re.sub(r' alt="([^"]*)"', lambda m: f' alt="{e(tr(lang, html.unescape(m.group(1))))}"', html_)
    html_ = re.sub(r' data-(?:lightbox|full)="[^"]*"', '', html_)
    return re.sub(r'src="(?!/|https?:)', 'src="/', html_)


# Category banners in the look of the homepage "MANY PRODUCTS / ONE PRODUCTION SYSTEM" hero (same background, two-tone
# title, lead, red button, white product discs), each with a small twist: disc count, row/arc layout, mirrored or
# shifted background, photo discs. Discs: (image, mode) — fit = product on white (multiply), cover = photo fills the disc.
S_ = '/assets/img/site/'
CATP = {
    'cat:nhua-cong-nghiep': dict(layout='row5', lead=('Solid and vented crates, trays and parts bins – many sizes and colours',
            'Thùng, khay và khay linh kiện thành đặc, thành rỗng – nhiều kích thước và màu sắc'),
        discs=[(S_ + 'thung-nhua-rong-hs012-adb24c-t.jpg', 'fit'), (S_ + 'ha019-removebg-preview-d7f05a-t.png', 'fit'),
               (S_ + 'khay-linh-kien-a6-929a12-t.jpg', 'fit'), (S_ + 'thung-nhua0rong-hs005-4-6089e9-t.jpg', 'fit'),
               (S_ + 'thung-nhua-dac-5-banh-xe-4-344427-t.jpg', 'fit')]),
    'cat:vo-thung-son': dict(layout='arc4', lead=('Plastic paint pails from 1 L to 18 L, made in Hoa An factories',
            'Vỏ thùng sơn nhựa từ 1 L đến 18 L, sản xuất tại nhà máy Hòa An'),
        discs=[(S_ + '1472203016-thung-son-1l-2-removebg-preview-2-b5d339-t.png', 'fit'), ('/assets/img/hero-prod-9.webp', 'fit'),
               (S_ + '1472202806-thung-son-10l-1-removebg-preview-e92bd2-t.png', 'fit'), ('/assets/img/catp/paint-18l.jpg?v=2', 'fit', 62)]),
    'cat:vo-xo-dau-mo': dict(layout='big3', lead=('20 L plastic pails for lubricant oil and grease', 'Vỏ xô nhựa 20 L đựng dầu nhớt và mỡ'),
        discs=[(S_ + 'thung-dung-mo-20l-6-ee10d3-t.jpg', 'fit'), (S_ + 'thung-dung-dau-20l-11-8ea82f-t.jpg', 'fit'),
               ('/assets/img/catp/oil-pail-white.jpg?v=2', 'fit', 66)]),
    'cat:nhua-cong-nghiep-thiet-bi-chan-nuoi-xay-dung': dict(layout='photo4', lead=(
            'Pig flooring, breeding-stock baskets, fruit baskets and brick molds', 'Sàn nhựa nuôi heo, khay rổ con giống, rổ hoa quả và khuôn gạch'),
        discs=[(S_ + 'san-nuoi-heo-1-85ac38-t.jpg', 'cover'), (S_ + 'san-nuoi-heo-4-a63c2f-t.jpg', 'fit'),
               (S_ + 'san-nuoi-heo-3-ad05cc-t.jpg', 'cover'), (S_ + 'san-nuoi-heo-2-d3e069-t.jpg', 'cover')]),
}
CATP_GEO = {   # (centre x, centre y, diameter) in the 1920-unit banner canvas; the homepage row is 465..1457 step 248, y 498, d 208
    'row5': [(465 + 248 * i, 498, 208) for i in range(5)],
    'arc4': [(589, 514, 208), (837, 490, 208), (1085, 490, 208), (1333, 514, 208)],
    'big3': [(681, 504, 236), (961, 504, 236), (1241, 504, 236)],
    'photo4': [(589 + 248 * i, 498, 212) for i in range(4)],
}


def catp_title(title):
    """Two-tone like the homepage (white words, then red). A long name splits at its first comma when two or more words
    follow it; otherwise at the valid point nearest the middle (ties -> earlier, like two_tone): the white part never ends
    with a joiner ("&", "VÀ", "UND", "ÖL-"…) and the red part never starts with "&" or a hyphen word ("-BOXEN"), preferably
    not with a word joiner either. No valid point (or one word) -> one colour."""
    head, sep, rest = title.partition(', ')
    if sep and len(rest.split()) >= 2:
        return e(head + ',') + ' <span class="red">' + e(rest) + '</span>'
    w = title.split()
    sym = {'&', '–', '-', '/', '|'}
    words = {'И', 'E', 'Y', 'ET', 'UND', 'EN', 'VÀ', 'DAN', 'VE', 'À', '및', 'और', 'AND'}
    def ok(k, strict):
        if w[k - 1] in sym | words or w[k - 1].endswith('-') or w[k] in sym or w[k].startswith('-'):
            return False
        return not (strict and w[k] in words)
    for strict in (True, False):
        ks = sorted((k for k in range(1, len(w)) if ok(k, strict)), key=lambda k: (abs(k - len(w) / 2), k))
        if ks:
            k = ks[0]
            return e(' '.join(w[:k])) + ' <span class="red">' + e(' '.join(w[k:])) + '</span>'
    return e(title)


def catp_banner(lang, n, name):
    cfg = CATP[n.id]
    geo = CATP_GEO[cfg['layout']]
    discs = ''.join(f'<li class="catp-{dc[1]}" style="--cx:{x};--cy:{y};--d:{d}' + (f';--fit:{dc[2]}%' if len(dc) > 2 else '')
                    + f'"><img src="{e(dc[0])}" alt="" loading="lazy"></li>' for dc, (x, y, d) in zip(cfg['discs'], geo))
    slug = n.id.split(':', 1)[-1]
    return (f'<div class="hero hero--products hero--catp hero--catp-{e(cfg["layout"])} catp--{e(slug)}"><div class="hero-stage">'
            f'<h1 class="hero-title">{e(name.upper())}</h1>'
            f'<a class="btn-learn" href="#list">{e(tr(lang, "LEARN MORE"))}</a>'
            f'<ul class="catp-discs catp-n{len(geo)}" aria-hidden="true">{discs}</ul></div></div>')


def cat_banner(lang, n, name, imgs=()):
    """The banner of a product list page: the homepage section banner of that line, or (other catalogue categories)
    the same resin-style banner with three of its product photos."""
    sec = HOME_BANNER_OF.get(n.id)
    src = _home_banner_src(sec) if sec else ''
    if src:
        return _banner_tr(lang, src)
    cards = ''.join(f'<li style="--i:{i}"><img src="{e(u)}" width="400" height="300" alt="" loading="lazy"></li>' for i, u in enumerate(list(imgs)[:3]))
    top = n  # sub-categories wear their top category's banner variant
    while top.parent in NODES and NODES[top.parent].kind == 'category':
        top = NODES[top.parent]
    slug = top.id.split(':', 1)[-1]
    blue = ' cat-hero--blue' if n.id in CATP else ''   # the 4 top lines: original title + photo cards on the standard blue background
    return (f'<div class="cat-hero cat-hero--garden cat-hero--resin cat-hero--gen cat-hero--{e(slug)}{blue}"><div class="cat-stage"><h1 class="cat-title">{e(name.upper())}</h1>'
            f'<a class="cat-btn" href="#list">{e(tr(lang, "LEARN MORE"))}</a>' + (f'<ul class="cat-cards">{cards}</ul>' if cards else '') + '</div></div>')


def banner_head(lang, n, name, lead, imgs=()):
    bc, ld = crumbs(lang, n)
    return (f'<section class="list-hero">{cat_banner(lang, n, name, imgs)}<div class="container crumbs-bar">{bc}</div><div class="container list-intro">'
            + (f'<p class="list-lead">{e(lead)}</p>' if lead else '') + '</div></section>\n'), ld


def render_category(lang, n):
    c = n.data
    name = t(lang, c.get('name') or n.title)
    items = products_in(n.id)
    thumbs = [img_src(first_image(p)['src'], 'thumb') for p in items if first_image(p)]
    for p_ in items:  # few products: fill the banner's three frames with their other photos
        for im in (p_.data.get('images') or [])[1:]:
            u = img_src(im['src'], 'thumb')
            if len(thumbs) < 3 and u not in thumbs:
                thumbs.append(u)
    hero_html, bc_ld = banner_head(lang, n, name, t(lang, c.get('intro')), thumbs)
    if items:
        groups = product_list(lang, items, cover=n.id == 'cat:hat-nhua-nguyen-sinh')
        if c.get('images'):
            groups += (f'<section class="cat-group"><div class="cat-group-h"><h2>{e(ui(lang, "Gallery"))}</h2></div><div class="prose-gallery prose-gallery--4" data-lightbox="{e(name)}">'
                       + ''.join(figure(lang, im, size='thumb', caption=False) for im in c['images']) + '</div></section>')
    else:
        imgs = c.get('images') or []
        gal = ('<div class="prose-gallery prose-gallery--3" data-lightbox="' + e(name) + '">' + ''.join(figure(lang, im, size='thumb') for im in imgs) + '</div>') if imgs else ''
        groups = f'<div class="empty-note"><p>{e(ui(lang, "This range is being updated. Contact us for the full catalogue and current models."))}</p></div>{gal}'
    points = ''
    if c.get('points'):
        points = '<ul class="hl-grid hl-grid--cat">' + ''.join(f'<li><span class="hl-ic">{icon("check")}</span><p>{e(t(lang, x))}</p></li>' for x in c['points']) + '</ul>'
    body = hero_html + f'<div class="container pg-body pg-body--list" id="list">{groups}{points}</div>\n' + cta_band(lang)
    title, desc = seo(lang, c, name, t(lang, c.get('intro')))
    list_ld = {'@type': 'ItemList', 'name': name, 'itemListElement': [
        {'@type': 'ListItem', 'position': i + 1, 'url': p.url(lang), 'name': t(lang, p.title)} for i, p in enumerate(items)]}
    return page_shell(lang, n, title, desc, body, first_image(n), [bc_ld, list_ld])


def oem_types(n):
    """(facet value, English label, first product) per product type of an OEM line, in catalogue order.
    Automotive & electronics parts are each their own type, so that line is grouped by application instead."""
    out = {}
    for q in n.data['items']:
        key, en = oem_facet(q)
        if key not in out:
            out[key] = (key, en, q)
    return list(out.values())


def oem_facet(q):
    if q['cat'] == 'automotive':
        en = q['chips'][0]
        return 'use:' + slugify(en), en
    en = dict(q['specs']).get('Type', q['chips'][0])
    return 'type:' + slugify(en), en


def oem_card(lang, q, i, show_badge):
    """.tcard for a catalogue product (same markup as tools/catalog.py card(), translated, absolute links)."""
    url = f'/product.html?id={q["id"]}&lang={lang}'
    key, typ = oem_facet(q)
    sib = CATALOG.siblings(q)
    by = CATALOG.GROUPS.get(q['group']) if q['group'] else None
    opts = dots = ''
    if sib and by == 'size':
        opts = '<ul class="tcard-opts">' + ''.join(
            f'<li><a href="/product.html?id={x["id"]}&amp;lang={lang}"{" aria-current=" + chr(34) + "true" + chr(34) if x is q else ""}>{e(x["opt"] if x["opt"][:1].isdigit() else tr(lang, x["opt"]))}</a></li>' for x in sib) + '</ul>'
    if sib and by == 'color':
        dots = '<ul class="tcard-dots">' + ''.join(
            f'<li><a href="/product.html?id={x["id"]}&amp;lang={lang}" style="--dot:{CATALOG.HEX[x["color"]]}" title="{e(tr(lang, x["color"]))}" aria-label="{e(tr(lang, x["color"]))}"{" aria-current=" + chr(34) + "true" + chr(34) if x is q else ""}></a></li>' for x in sib) + '</ul>'
    elif q['color']:
        dots = f'<ul class="tcard-dots"><li><span style="--dot:{CATALOG.HEX[q["color"]]}" title="{e(tr(lang, q["color"]))}" aria-label="{e(tr(lang, q["color"]))}" aria-current="true"></span></li></ul>'
    name = tr(lang, q['name'])
    subj = 'Quote: ' + q['name']
    badge = tr(lang, typ) if show_badge else tr(lang, CATALOG.CATS[q['cat']]['badge'])
    return (f'<article class="tcard" data-f="{e(key)}" data-n="{e(name)}" data-i="{i}">'
            f'<a class="tcard-media" href="{e(url)}" tabindex="-1" aria-hidden="true"><img class="tcard-img" src="/{e(q["img"])}" width="400" height="400" alt="{e(name)}" loading="lazy"></a>'
            f'<div class="tcard-body"><span class="tcard-badge">{e(badge)}</span><h3 class="tcard-t"><a href="{e(url)}">{e(name)}</a></h3>{opts}{dots}'
            f'<p class="tcard-price">{e(ui(lang, "Contact for price"))}</p><p class="tcard-sub">{e(tr(lang, "Your colors, logo & packaging"))}</p>'
            f'<div class="tcard-foot"><span class="tcard-cert">{CRED_CK}{e(ui(lang, "SGS-verified factory"))}</span>'
            f'<a class="tcard-q" href="mailto:{EMAIL}?subject={subj.replace(" ", "%20")}">{icon("plus")}{e(ui(lang, "Get a quote"))}</a></div></div></article>')


def render_oemline(lang, n):
    c = CATALOG.CATS[n.data['cat']]
    name = t(lang, n.title)
    lead = tr(lang, c['about'][0])
    hero_html, bc_ld = banner_head(lang, n, name, lead)
    items = n.data['items']
    types = oem_types(n)
    cards = [(oem_card(lang, q, i, len(types) > 1), [oem_facet(q)[0]], None) for i, q in enumerate(items)]
    for key, en, _ in types:
        FACET_TEXT[key] = en
    lst = product_list(lang, [], prebuilt=cards)
    gal = ''
    if c['gallery']:
        gal = (f'<section class="cat-group"><div class="cat-group-h"><h2>{e(ui(lang, "Gallery"))}</h2></div><div class="prose-gallery prose-gallery--3" data-lightbox="{e(name)}">'
               + ''.join(f'<figure><img src="/{e(src)}" data-full="/{e(src)}" width="800" height="800" alt="{e(tr(lang, alt))}" loading="lazy"></figure>' for src, alt in c['gallery'])
               + '</div></section>')
    about = '<ul class="hl-grid hl-grid--cat">' + ''.join(f'<li><span class="hl-ic">{icon("check")}</span><p>{e(tr(lang, x))}</p></li>' for x in c['about']) + '</ul>'
    body = hero_html + f'<div class="container pg-body pg-body--list" id="list">{lst}{gal}{about}</div>\n' + cta_band(lang)
    title = name + ' – ' + ui(lang, 'OEM product lines') + ' | Hoa An Plastic'
    list_ld = {'@type': 'ItemList', 'name': name, 'itemListElement': [
        {'@type': 'ListItem', 'position': i + 1, 'url': f'{SITE}/product.html?id={q["id"]}', 'name': tr(lang, q['name'])} for i, q in enumerate(items)]}
    return page_shell(lang, n, title, lead, body, None, [bc_ld, list_ld])


# product-line discs on the products hub: homepage cut-outs (pop out of the disc) where one fits the line,
# else the line's own product photo fitted into the disc
LINE_DISC = {
    'hat-nhua-nguyen-sinh': ('cover', None),
    'nhua-cong-nghiep': ('bare', '/assets/img/hero-prod-3.webp'),
    'vo-thung-son': ('bare', '/assets/img/hero-prod-9.webp'),
    'oem-garden': ('bare', '/assets/img/hero-prod-13.webp'),
    'oem-construction': ('bare', '/assets/img/hero-prod-1.webp'),
    'oem-packaging': ('bare', '/assets/img/hero-prod-7.webp'),
    'oem-automotive': ('bare', '/assets/img/hero-prod-4.webp'),
}


def render_products_hub(lang, n):
    """All products on one page: line tiles, then every catalogue + OEM product in one filterable grid
    (quick bar = resin producers with their logos, like a retail brand bar)."""
    tops = ['hat-nhua-nguyen-sinh', 'nhua-cong-nghiep', 'vo-thung-son', 'nhua-cong-nghiep-thiet-bi-chan-nuoi-xay-dung', 'vo-xo-dau-mo']
    name = ui(lang, 'Products')
    # line tiles
    tiles, cards, i = [], [], 0
    for old in tops:
        cn = NODES['cat:' + old]
        prods = products_in(cn.id)
        mode, src = LINE_DISC.get(old, ('fit', None))
        if not src:
            im = next((first_image(p_) for p_ in prods if first_image(p_)), None)
            src = img_src(im['src'], 'thumb') if im else ''
        tiles.append({'href': cn.path(lang), 'src': src, 'mode': mode, 'title': cat_label(lang, old), 'badge': len(prods)})
        for p in prods:
            f, num = facets(p)
            cards.append((tcard(lang, p, ['line:' + old] + f, num, i, True), ['line:' + old] + f, num))
            i += 1
    for c, _, _, _, img in OEM_LINES_DEF:
        on = NODES['oem:' + c]
        mode, src = LINE_DISC.get('oem-' + c, ('fit', '/' + on.data['items'][0]['img']))
        tiles.append({'href': on.path(lang), 'src': src, 'mode': mode, 'title': t(lang, on.title), 'badge': len(on.data['items'])})
        for key, en, _ in oem_types(on):
            FACET_TEXT[key] = en
        for q in on.data['items']:
            fv = ['line:oem-' + c, oem_facet(q)[0]]
            html_ = oem_card(lang, q, i, True).replace(f'data-f="{e(oem_facet(q)[0])}"', f'data-f="{e(" ".join(fv))}"', 1)
            cards.append((html_, fv, None))
            i += 1
    bc, bc_ld = crumbs(lang, n)
    # banner = the homepage "MANY PRODUCTS / ONE PRODUCTION SYSTEM" hero (same classes, so the same headline, lead and
    # button styles); the product-line discs live under "All products"
    hero_html = (f'<section class="hero hero--products hero--lines" aria-labelledby="phub-title"><div class="hero-stage">'
                 f'<h1 class="hero-title" id="phub-title">{e(tr(lang, "All Hoa An products", "Tất cả sản phẩm Hòa An").upper())}</h1>'
                 f'<a class="btn-learn" href="#list">{e(ui(lang, "View all").upper())}</a></div></section>'
                 f'<div class="container crumbs-bar">{bc}</div>')
    lst = product_list(lang, [], prebuilt=cards, quick_group='brand')
    brands = ''.join(f'<li><img src="/assets/img/brands/{f}" alt="{e(k.upper() if k != "lotte" else "Lotte Chemical")}" width="120" height="40" loading="lazy"></li>' for k, f in BRAND_LOGO.items())
    body = hero_html + f'''<div class="container pg-body pg-body--list phub" id="list">
<section class="phub-sec"><div class="phub-h"><h2>{e(ui(lang, 'All products'))}</h2></div>{disc_row(lang, tiles, "drow--mini")}{lst}</section>
<section class="phub-sec phub-brands"><div class="phub-h"><h2>{e(ui(lang, 'Resin producers we supply'))}</h2><p>{e(ui(lang, 'Virgin resin from leading producers, with clear documentation of origin.'))}</p></div><ul class="brand-strip">{brands}<li class="brand-txt">SCG</li><li class="brand-txt">Formosa</li><li class="brand-txt">NSRP</li></ul></section>
</div>
''' + cta_band(lang)
    title = ui(lang, 'Product categories') + ' | Hoa An Plastic'
    desc = tr(lang, 'Plastic products from Hoa An, Bac Ninh: virgin resin, industrial crates and parts bins, paint buckets, oil pails and OEM molding.',
              'Sản phẩm nhựa Hòa An, Bắc Ninh: hạt nhựa nguyên sinh, khay thùng công nghiệp, khay linh kiện, vỏ thùng sơn, xô dầu mỡ và gia công OEM.')
    return page_shell(lang, n, title, desc, body, None, [bc_ld])


def render_page(lang, n):
    p = n.data or {}
    title_txt = t(lang, p.get('title') or n.title)
    hero_html, bc_ld = hero(lang, n, title_txt, t(lang, p.get('lead')))
    side = ''
    parent = NODES.get(n.parent) if n.parent else None
    group = parent if parent and parent.kind == 'hub' else (n if n.kind == 'hub' else None)
    if group:
        items = [group.id] + group.children
        side = f'<aside class="side-nav"><p class="side-h">{e(ui(lang, "In this section"))}</p><ul>' + ''.join(
            f'<li><a href="{e(NODES[i].path(lang))}"{" aria-current=" + chr(34) + "page" + chr(34) if i == n.id else ""}>{e(t(lang, NODES[i].short or NODES[i].title))}</a></li>' for i in items) + '</ul></aside>'
    content = sections_html(lang, p.get('sections'))
    if n.id == 'page:ho-so-nang-luc':
        content += (f'<p class="dl-row"><a class="btn-primary btn-q" href="{PROFILE_URL}" target="_blank" rel="noopener">{icon("arrow")}'
                    f'{e(ui(lang, "Download company profile"))}</a></p>')
    if n.kind == 'hub' and n.children:
        content += '<div class="hub-cards">' + ''.join(card(lang, NODES[c]) for c in n.children) + '</div>'
    if not content.strip():
        content = f'<div class="empty-note"><p>{e(ui(lang, "This range is being updated. Contact us for the full catalogue and current models."))}</p></div>'
    body = hero_html + f'<div class="container pg-body pg-body--side">{side}<article class="prose">{content}</article></div>\n' + cta_band(lang)
    title, desc = seo(lang, p, title_txt, t(lang, p.get('lead')))
    return page_shell(lang, n, title, desc, body, first_image(n), [bc_ld])


def news_items(cat=None):
    items = [NODES[c] for c in NODES['news'].children if NODES[c].kind == 'article']
    if cat:
        items = [i for i in items if i.data.get('news_category') == cat]
    return sorted(items, key=lambda x: x.data.get('date') or '0000', reverse=True)


def news_tag(lang, a):
    return {'internal': ui(lang, 'Internal news'), 'knowledge': ui(lang, 'Plastics knowledge'), 'company': ui(lang, 'Company news')}.get(a.data.get('news_category'), ui(lang, 'News'))


def read_min(a):
    """Reading time from the English text (about 200 words a minute)."""
    p = a.data
    words = len(((p.get('lead') or {}).get('en') or '').split())
    for s_ in p.get('sections') or []:
        for x in (s_.get('paragraphs') or []) + (s_.get('bullets') or []):
            words += len((x.get('en') or '').split())
    return max(1, round(words / 200))


def news_meta(lang, a, tag=True, read=True):
    d = a.data.get('date')
    return ('<span class="post-meta">' + (f'<span class="post-tag">{e(news_tag(lang, a))}</span>' if tag else '')
            + (f'<time datetime="{d}" data-no-i18n>{d[8:10]}.{d[5:7]}.{d[:4]}</time>' if d else '')
            + (f'<span class="post-read">{read_min(a)} {e(ui(lang, "min read"))}</span>' if read else '') + '</span>')


def news_media(lang, a, size='thumb', w=480, h=320):
    im = first_image(a)
    return (f'<img src="{e(img_src(im["src"], size))}" alt="" loading="lazy" width="{w}" height="{h}">' if im
            else f'<span class="card-ph">{icon("image")}</span>')


def news_card(lang, a):
    im = first_image(a)
    media = f'<img src="{e(img_src(im["src"], "thumb"))}" alt="" loading="lazy" width="480" height="320">' if im else f'<span class="card-ph">{icon("image")}</span>'
    cat = news_tag(lang, a)
    d = a.data.get('date')
    return (f'<article class="ncard"><a class="ncard-media" href="{e(a.path(lang))}" tabindex="-1" aria-hidden="true">{media}</a><div class="ncard-body">'
            f'{news_meta(lang, a, read=False)}'
            f'<h2><a href="{e(a.path(lang))}">{e(t(lang, a.title))}</a></h2><p>{e(t(lang, a.data.get("lead")))}</p></div></article>')


def render_article(lang, n):
    p = n.data
    title_txt = t(lang, p['title'])
    d = p.get('date')
    meta = f'<p class="art-meta">{e(ui(lang, "Published"))}: <time datetime="{d}" data-no-i18n>{d[8:10]}.{d[5:7]}.{d[:4]}</time></p>' if d else ''
    hero_html, bc_ld = hero(lang, n, title_txt, t(lang, p.get('lead')), meta)
    more = [a for a in news_items() if a.id != n.id][:3]
    aside = f'<aside class="side-nav side-nav--news"><p class="side-h">{e(ui(lang, "Latest news"))}</p>' + ''.join(
        f'<a class="side-post" href="{e(a.path(lang))}">{e(t(lang, a.title))}</a>' for a in more) + '</aside>'
    body = hero_html + f'<div class="container pg-body pg-body--side">{aside}<article class="prose">{sections_html(lang, p.get("sections"))}<p><a class="more-link" href="{e(NODES["news"].path(lang))}">{e(ui(lang, "Back to news"))}{icon("arrow")}</a></p></article></div>\n' + cta_band(lang)
    title, desc = seo(lang, p, title_txt, t(lang, p.get('lead')))
    im = first_image(n)
    art_ld = {'@type': 'Article', 'headline': title_txt, 'datePublished': d, 'author': {'@id': SITE + '/#org'}, 'publisher': {'@id': SITE + '/#org'},
              'mainEntityOfPage': n.url(lang), 'image': (SITE + img_src(im['src']) if im and img_src(im['src']).startswith('/') else (im['src'] if im else None))}
    return page_shell(lang, n, title, desc, body, im, [bc_ld, art_ld])


CONTACTS = [
    ('Factory No. 1', T('Lô V.8, KCN Khai Sơn, Phường Trí Quả, Tỉnh Bắc Ninh', 'Lot V.8, Khai Son Industrial Park, Tri Qua Ward, Bac Ninh Province, Vietnam')),
    ('Factory No. 2', T('Lô VIII.4, KCN Khai Sơn, Phường Trí Quả, Tỉnh Bắc Ninh', 'Lot VIII.4, Khai Son Industrial Park, Tri Qua Ward, Bac Ninh Province, Vietnam')),
]



# ---------------------------------------------------------------- mission & vision block (About page + homepage)
MV_ALT = ('Aerial view of Hoa An plastic factory, ISO 9001:2015', 'Toàn cảnh nhà máy nhựa Hòa An từ trên cao, ISO 9001:2015')


def mv_parts(lang):
    """Mission & vision text in one language: (quote, [(heading, [paragraph, ...]), ...]); **…** = bold brand phrase."""
    mv = PAGES.get('su-menh-tam-nhin') or {}
    return t(lang, mv.get('quote')), [(t(lang, s_.get('heading')), [t(lang, x) for x in s_.get('paragraphs') or []])
                                      for s_ in mv.get('sections') or []]


def mv_body(lang, img):
    """Factory photo strip, commitment quote card over its lower edge, then Vision | Mission columns with big headings
    + two-tone rule (styles: "Mission & vision v3" at the end of styles.css)."""
    def rich(x):
        return re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', e(x))
    quote, secs = mv_parts(lang)
    cols = ''.join(f'<article class="mv3-col"><h3 class="mv3-h">{e(h)}</h3>' + ''.join(f'<p>{rich(x)}</p>' for x in ps) + '</article>'
                   for h, ps in secs)
    return (f'<figure class="mv3-photo"><img src="{img}" width="2000" height="1125" loading="lazy" decoding="async" alt="{e(tr(lang, *MV_ALT))}"></figure>'
            + (f'<blockquote class="mv3-quote"><span class="mv3-qm" aria-hidden="true">“</span><p>{rich(quote)}</p></blockquote>' if quote else '')
            + f'<div class="mv3-cols">{cols}</div>')


def write_home_mv():
    """Homepage copy of the About page's Mission & vision block (English source between <!-- home-mv --> markers in
    index.html) + its translations as a marked Object.assign line in every assets/i18n/<lang>.js (replaced on rerun).
    i18n.js keys every text run on its own, so bold phrases split a paragraph into runs: they are paired run by run;
    when a language has a different number of bold phrases, the first run takes the whole plain paragraph."""
    fp = os.path.join(ROOT, 'index.html')
    s = open(fp, encoding='utf-8').read()
    block = ('<!-- home-mv:start (generated by tools/build.py from content/pages.json "su-menh-tam-nhin": edit it there) -->\n'
             '      <div class="about-block mv3" aria-labelledby="vm-title">\n'
             '        <div class="mv3-head"><div class="ab-head"><span class="ab-eyebrow">What drives us</span>'
             '<h2 class="section-title" id="vm-title">Mission &amp; vision</h2></div></div>\n'
             '        ' + mv_body('en', 'assets/img/full/about-aerial.webp') + '\n      </div>\n      <!-- home-mv:end -->')
    if '<!-- home-mv:start' in s:
        s = re.sub(r'<!-- home-mv:start.*?<!-- home-mv:end -->', lambda m: block, s, count=1, flags=re.S)
    else:
        a = s.index('<div class="about-block')
        a = s.index('<div class="about-block', a + 1)          # 2nd about block = vision / mission
        assert 'aria-labelledby="vm-title"' in s[a:a + 80]
        b = s.index('<div class="about-block', a + 1)          # next block (Inside Hoa An)
        b = s.rindex('</div>', a, b) + len('</div>')
        s = s[:a] + block + s[b:]
    open(fp, 'w', encoding='utf-8').write(s)
    norm = lambda x: ' '.join(x.split())   # noqa: E731
    en_q, en_secs = mv_parts('en')
    en_paras = [en_q] + [p for _, ps in en_secs for p in ps]
    for lang in LANGS:
        if lang == 'en':
            continue
        q, secs = mv_parts(lang)
        d = {'What drives us': ui(lang, 'What drives us'), 'Mission & vision': t(lang, NODES['page:su-menh-tam-nhin'].short),
             MV_ALT[0]: tr(lang, *MV_ALT)}
        for (eh, _), (lh, _) in zip(en_secs, secs):
            d[eh] = lh
        for a_, b_ in zip(en_paras, [q] + [p for _, ps in secs for p in ps]):
            pa, pb = re.split(r'\*\*', a_), re.split(r'\*\*', b_)
            if len(pa) == len(pb):
                d.update({norm(x): norm(y) for x, y in zip(pa, pb) if norm(x)})
            else:
                runs = [norm(x) for x in pa if norm(x)]
                d.update({k: '' for k in runs[1:]})
                d[runs[0]] = norm(b_.replace('**', ''))
        d = {k: v for k, v in d.items() if k != v}
        jp = os.path.join(ROOT, 'assets', 'i18n', lang + '.js')
        js = open(jp, encoding='utf-8').read()
        js = re.sub(r'\n?/\*home-mv\*/[^\n]*', '', js)
        js = js.rstrip('\n') + '\n/*home-mv*/Object.assign(window.HA_I18N["' + lang + '"],' + json.dumps(d, ensure_ascii=False) + ');\n'
        open(jp, 'w', encoding='utf-8').write(js)


def home_intro_block(lang):
    """The "COMPANY INTRODUCTION" block (content/about-intro.html; it left the homepage in Dec 2026, client request), translated
    for a static page: text runs and alt text through the homepage dictionaries, image paths made absolute."""
    src = re.sub(r'<!--.*?-->', '', open(os.path.join(CONTENT, 'about-intro.html'), encoding='utf-8').read(), flags=re.S)
    body = re.sub(r'>([^<>]*\S[^<>]*)<', lambda x: '>' + e(tr(lang, html.unescape(re.sub(r'\s+', ' ', x.group(1)).strip()))) + '<', src)
    body = re.sub(r' alt="([^"]*)"', lambda x: f' alt="{e(tr(lang, html.unescape(x.group(1))))}"', body)
    body = re.sub(r'src="(?!/|https?:)', 'src="/', body)
    return f'<div class="container intro">{body}</div>'


def render_about(lang, n):
    """About landing page: overview, CEO message, mission & vision, organization, history, company profile."""
    P = lambda old: PAGES.get(old) or {}   # noqa: E731
    intro, ceo, mv, org, hist, prof = (P(o) for o in ('gioi-thieu', 'thong-diep-ceo', 'su-menh-tam-nhin', 'so-do-to-chuc',
                                                       'lich-su-hinh-thanh', 'ho-so-nang-luc'))
    stats = ''.join(f'<li><b data-no-i18n>{v}</b><span>{e(ui(lang, k))}</span></li>' for v, k in
                    [('2006', 'Founded in Bac Ninh'), ('50.000 m²' if lang in ('vi', 'de', 'es', 'pt', 'it', 'nl', 'id', 'tr') else '50,000 m²', 'Factory site'),
                     ('ISO 9001:2015', 'Quality management')])
    hero_html, bc_ld = hero(lang, n, ui(lang, 'About Hoa An'), t(lang, intro.get('lead')), f'<ul class="ab-stats">{stats}</ul>')
    secs = [('overview', ui(lang, 'Overview'))] + [(NODES[i].anchor, t(lang, NODES[i].short)) for i in ABOUT_ANCHORS]
    subnav = ('<nav class="ab-nav" aria-label="' + e(ui(lang, 'In this section')) + '"><div class="container ab-nav-in"><ul>'
              + ''.join(f'<li><a href="#{a}">{e(lbl)}</a></li>' for a, lbl in secs) + '</ul></div></nav>')

    def head2(anchor, eyebrow, title):
        return f'<div class="ab-head"><span class="ab-eyebrow">{e(eyebrow)}</span><h2 class="ab-title">{e(title)}</h2></div>'

    def paras(sec):
        return ''.join(f'<p>{e(t(lang, x))}</p>' for x in sec.get('paragraphs') or [])

    def imgs_of(page):
        return [im for s_ in page.get('sections') or [] for im in s_.get('images') or []]

    label = dict(secs)
    # overview
    ov_text = ''.join(f'<h3>{e(t(lang, s_.get("heading")))}</h3>{paras(s_)}' for s_ in intro.get('sections') or [] if s_.get('paragraphs'))
    ov_imgs = imgs_of(intro)[:3]
    mosaic = ('<div class="ab-mosaic" data-lightbox="' + e(label['overview']) + '">' + ''.join(figure(lang, im, size='full' if i == 0 else 'thumb') for i, im in enumerate(ov_imgs)) + '</div>') if ov_imgs else ''
    overview = f'<section class="ab-sec" id="overview"><div class="container ab-split">{"<div class=" + chr(34) + "ab-copy" + chr(34) + ">" + head2("overview", "Hoa An Plastic", t(lang, intro.get("title"))) + ov_text + "</div>"}{mosaic}</div></section>'
    home_intro = home_intro_block(lang)   # the homepage COMPANY INTRODUCTION block itself (same markup + styles.css rules)
    if home_intro:
        overview = f'<section class="ab-sec ab-intro" id="overview">{home_intro}</section>'
    # CEO message
    c_imgs = imgs_of(ceo)
    c_imgs = sorted(c_imgs, key=lambda im: -img_dims(im['src'], 'full')[0])   # the real photo, not the small quote icon
    portrait = figure(lang, c_imgs[0], cls='ab-portrait', caption=False) if c_imgs else ''
    # CEO message: the (landscape) portrait on top beside the heading + signature line, the letter full width underneath
    # one card per topic (a topic never breaks across columns); the closing "Sincerely, name – title" becomes a signature row
    c_secs = [s_ for s_ in ceo.get('sections') or [] if s_.get('paragraphs')]
    c_sig = ''
    if c_secs and len(c_secs[-1]['paragraphs']) > 1:
        lines = [x.strip() for x in t(lang, c_secs[-1]['paragraphs'][-1]).split('\n') if x.strip()]
        if len(lines) == 2:
            c_sig = f'<p class="ab-ceo-sig"><span>{e(lines[0])}</span><b>{e(lines[1])}</b></p>'
            c_secs[-1] = dict(c_secs[-1], paragraphs=c_secs[-1]['paragraphs'][:-1])
    c_cols = ''.join(f'<div class="ab-ceo-col"><span class="ab-ceo-no" data-no-i18n>{i:02d}</span>'
                     + (f'<h3>{e(t(lang, s_.get("heading")))}</h3>' if s_.get('heading') else '') + paras(s_) + '</div>'
                     for i, s_ in enumerate(c_secs, 1))
    ceo_html = (f'<section class="ab-sec ab-sec--tint" id="ceo-message"><div class="container ab-ceo ab-ceo--stack">'
                f'<div class="ab-ceo-top"><div class="ab-ceo-side" data-lightbox="{e(label["ceo-message"])}">{portrait}</div>'
                f'<div class="ab-ceo-intro">{head2("ceo-message", ui(lang, "From our CEO"), t(lang, ceo.get("title")))}<p class="ab-sign">{e(t(lang, ceo.get("lead")))}</p></div></div>'
                f'<div class="ab-copy ab-ceo-body">{c_cols}</div>{c_sig}</div></section>')
    # mission & vision v3 (layout of the old site's infographic): mv_body() is shared with the homepage (write_home_mv)
    mv_html = (f'<section class="ab-sec mv3" id="mission-vision"><div class="container"><div class="mv3-head">{head2("mission-vision", ui(lang, "What drives us"), label["mission-vision"])}</div>'
               + mv_body(lang, '/assets/img/full/about-aerial.webp') + '</div></section>')
    # organization chart
    o_imgs = imgs_of(org)
    org_html = (f'<section class="ab-sec ab-sec--tint" id="organization"><div class="container">{head2("organization", ui(lang, "How we are organized"), label["organization"])}'
                + (f'<div class="ab-org" data-lightbox="{e(label["organization"])}">{figure(lang, o_imgs[0], caption=False)}</div>' if o_imgs else '')
                + '</div></section>')
    # history timeline
    items = ''
    for s_ in hist.get('sections') or []:
        hd = t(lang, s_.get('heading'))
        m = re.match(r'^\s*([0-9]{4}(?:\s*[–-]\s*(?:[0-9]{4}|\S+))?)\s*[–-]\s*(.+)$', hd)
        year, what = (m.group(1), m.group(2)) if m else ('', hd)
        items += f'<li><span class="ab-year" data-no-i18n>{e(year)}</span><div class="ab-tl-card"><h3>{e(what)}</h3>{paras(s_)}</div></li>'
    hist_html = f'<section class="ab-sec" id="history"><div class="container">{head2("history", ui(lang, "Since 2006"), label["history"])}<ol class="ab-tl">{items}</ol></div></section>'
    # company profile
    prof_html = (f'<section class="ab-sec" id="company-profile"><div class="container"><div class="ab-profile"><div><span class="ab-eyebrow">{e(ui(lang, "Download"))}</span>'
                 f'<h2 class="ab-title">{e(label["company-profile"])}</h2><p>{e(t(lang, prof.get("lead")))}</p></div>'
                 f'<a class="btn-primary btn-q" href="{PROFILE_URL}" target="_blank" rel="noopener">{icon("arrow")}{e(ui(lang, "Download company profile"))}</a></div></div></section>')
    body = hero_html + subnav + overview + ceo_html + mv_html + org_html + hist_html + prof_html + cta_band(lang)
    title, desc = seo(lang, intro, ui(lang, 'About Hoa An'), t(lang, intro.get('lead')))
    about_ld = {'@type': 'AboutPage', 'name': title, 'url': n.url(lang), 'about': {'@id': SITE + '/#org'}}
    return page_shell(lang, n, title, desc, body, ov_imgs[0] if ov_imgs else None, [bc_ld, about_ld])


# ---------------------------------------------------------------- shared blocks for landing-style pages (services, support, contact)
_HOME_SRC = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()


def _txt(x):
    return html.unescape(re.sub(r'<[^>]+>', '', x)).strip()


HOME_FAQ = [(_txt(q), _txt(a)) for q, a in re.findall(r'<span class="faq-q">(.*?)</span>.*?<div class="faq-a">(.*?)</div>', _HOME_SRC, re.S)]
HOME_WHY = [(_txt(h), [x for x in (_txt(y) for y in re.split(r'<[^>]+>', p)) if x]) for h, p in
            re.findall(r'<li class="why-card">(?:(?!</li>).)*?<h3[^>]*>(.*?)</h3><p>(.*?)</p>', _HOME_SRC, re.S)]   # inline tags split a text into dictionary keys
HOME_WHY_ART = re.findall(r'<li class="why-card">(<svg class="why-icon".*?</svg>)', _HOME_SRC, re.S)   # homepage two-tone why icons
HOME_STEPS = [(src, _txt(alt), _txt(h), _txt(p)) for src, alt, h, p in
              re.findall(r'<li><img src="(assets/img/step-\d+\.webp)"[^>]*alt="([^"]*)"><div class="step-cap"><h3>(.*?)</h3><p>(.*?)</p>', _HOME_SRC)]


def sec_head(eyebrow, title, sub=''):
    return (f'<div class="ab-head"><span class="ab-eyebrow">{e(eyebrow)}</span><h2 class="ab-title">{e(title)}</h2>'
            + (f'<p class="lp-sub">{e(sub)}</p>' if sub else '') + '</div>')


def faq_block(lang, pairs, start=1):
    """Same accordion markup as the homepage FAQ (.faq-item), so it looks and behaves the same."""
    return '<div class="faq-list lp-faq">' + ''.join(
        f'<details class="faq-item"{" open" if i == 0 else ""}><summary><span class="faq-n" aria-hidden="true" data-no-i18n>{i + start:02d}</span>'
        f'<span class="faq-q">{e(q)}</span><span class="faq-ic" aria-hidden="true"></span></summary><div class="faq-a"><p>{e(a)}</p></div></details>'
        for i, (q, a) in enumerate(pairs)) + '</div>'


def home_faq(lang, idx):
    return [(tr(lang, HOME_FAQ[i][0]), tr(lang, HOME_FAQ[i][1])) for i in idx if i < len(HOME_FAQ)]


STEP_PHOTOS = ['cap-cnc-4.webp', 'cap-inj-4.webp', 'cap-asm-4.webp', 'cap-asm-5.webp']   # homepage step thumbs are round crops


def steps_block(lang, n=4):
    """The homepage production journey (tooling -> molding -> QC -> packing) as numbered photo steps."""
    return '<ol class="lp-steps">' + ''.join(
        f'<li><figure><img src="/assets/img/{STEP_PHOTOS[i]}" width="960" height="540" alt="" loading="lazy"></figure>'
        f'<span class="lp-step-n" data-no-i18n>{i + 1:02d}</span><h3>{e(tr(lang, h))}</h3><p>{e(tr(lang, p))}</p></li>'
        for i, (src, alt, h, p) in enumerate(HOME_STEPS[:n])) + '</ol>'


def why_block(lang, n=6, art=False):
    """art=True: the homepage illustrated icons instead of the small check badge."""
    def ic(i):
        if art and i < len(HOME_WHY_ART):
            return f'<span class="lp-art">{HOME_WHY_ART[i]}</span>'
        return f'<span class="lp-ic">{icon("check")}</span>'
    return f'<ul class="lp-why{" lp-why--art" if art else ""}">' + ''.join(
        f'<li>{ic(i)}<h3>{e(tr(lang, h))}</h3><p>{e(" ".join(tr(lang, x) for x in p))}</p></li>' for i, (h, p) in enumerate(HOME_WHY[:n])) + '</ul>'


MOLDING_ID = 'page:gia-cong-san-xuat-nhua'
MOLDING_PHOTOS = ['/assets/img/full/gallery-01.webp', '/assets/img/full/cap-robot-5.webp', '/assets/img/intro-factory.webp']
METHOD_PHOTOS = ['/assets/img/cap-inj-3.webp', '/assets/img/cap-hose-2.webp', '/assets/img/products/p-pack-7.webp', '/assets/img/garden-card-2.webp']
MOLDING_LINE_PHOTOS = {'garden': 'garden-card-1.webp', 'construction': 'construction-3.webp', 'packaging': 'products/p-pack-5.webp', 'automotive': 'products/p-auto-6.webp'}   # no baked-in labels


def method_cards(lang, bullets):
    """'Injection molding: molten plastic …' -> photo card with the method name as its title."""
    out = ''
    for i, b in enumerate(bullets):
        txt = t(lang, b)
        m = re.match(r'^([^:：]{2,40})[:：]\s*(.+)$', txt, re.S)
        head, body = (m.group(1), m.group(2)) if m else ('', txt)
        body = body[:1].upper() + body[1:]
        src = METHOD_PHOTOS[i % len(METHOD_PHOTOS)]
        out += (f'<li class="mtd-card"><figure class="mtd-media"><img src="{src}" alt="{e(head)}" loading="lazy" width="640" height="480"></figure>'
                f'<div class="mtd-body"><span class="mtd-n" data-no-i18n>{i + 1:02d}</span>{f"<h3>{e(head)}</h3>" if head else ""}<p>{e(body)}</p></div></li>')
    return f'<ul class="mtd-grid">{out}</ul>'


def oem_lines_block(lang, photos=None):
    oem = ''.join(f'<a class="oemcard" href="{e(NODES["oem:" + c].path(lang))}"><img src="/assets/img/{(photos or {}).get(c, img)}" alt="" loading="lazy" width="287" height="213"><span>{e(t(lang, NODES["oem:" + c].title))}</span></a>'
                  for c, _, _, _, img in OEM_LINES_DEF)
    return f'<div class="oemcards">{oem}</div>'


def tick_cards(lang, items, ic='check'):
    return '<ul class="lp-ticks">' + ''.join(f'<li><span class="lp-ic">{lu(ic) if ic in LUCIDE else icon(ic)}</span><p>{e(t(lang, x))}</p></li>' for x in items) + '</ul>'


def hero_actions(lang, subject=''):
    mail = f'mailto:{EMAIL}' + (f'?subject={subject}' if subject else '')
    return (f'<div class="lp-actions"><a class="btn-primary btn-q" href="{e(mail)}">{icon("mail")}{e(ui(lang, "Request a Quote"))}</a>'
            f'<a class="btn-outline btn-w lp-ghost" href="{WHATSAPP}" target="_blank" rel="noopener">{icon("chat")}{e(ui(lang, "Chat now"))}</a></div>')


def lp_stats(lang):
    big = lang in ('vi', 'de', 'es', 'pt', 'it', 'nl', 'id', 'tr')
    return '<ul class="ab-stats">' + ''.join(f'<li><b data-no-i18n>{v}</b><span>{e(ui(lang, k))}</span></li>' for v, k in [
        ('115', 'Injection molding machines'), ('90–1.400 t' if big else '90–1,400 t', 'Clamping force'), ('110', 'Robots & automation'),
        ('ISO 9001:2015', 'Quality management')]) + '</ul>'


_HOME_ALT = {}


def home_alt(lang, src):
    """Caption of a homepage photo (same file, thumb or full), translated – used where build.py reuses that photo."""
    if not _HOME_ALT:
        for tag in re.findall(r'<img\b[^>]*>', _HOME_SRC):
            alt = re.search(r' alt="([^"]+)"', tag)
            for u in re.findall(r' (?:src|data-full)="([^"]+)"', tag) if alt else []:
                _HOME_ALT.setdefault(os.path.basename(u.split('?')[0]), html.unescape(alt.group(1)))
    en = _HOME_ALT.get(os.path.basename(src.split('?')[0]))
    return tr(lang, en) if en else ''


def mosaic(lang, imgs, label):
    """imgs: content image dicts or local '/assets/...' paths (up to 3)."""
    out = ''
    for i, im in enumerate(imgs[:3]):
        if isinstance(im, str):
            out += f'<figure><img src="{e(im)}" data-full="{e(im)}" alt="{e(home_alt(lang, im))}" loading="lazy" width="800" height="600"></figure>'
        else:
            out += figure(lang, im, size='full' if i == 0 else 'thumb', caption=False)
    return f'<div class="ab-mosaic" data-lightbox="{e(label)}">{out}</div>' if out else ''


SERVICE_META = {   # page id -> (icon, fallback photos, homepage FAQ indexes)
    'page:gia-cong-san-xuat-nhua': ('factory', ['/assets/img/cap-inj-1.webp', '/assets/img/cap-inj-2.webp', '/assets/img/cap-robot-1.webp'], [0, 6, 7, 9]),
    'page:san-pham-oem': ('layers', ['/assets/img/cap-asm-1.webp', '/assets/img/cap-asm-2.webp', '/assets/img/cap-asm-3.webp'], [1, 5, 10, 11, 12]),
    'page:thiet-ke-che-tao-khuon-mau': ('drafting-compass', ['/assets/img/cap-cnc-1.webp', '/assets/img/cap-cnc-2.webp', '/assets/img/cap-cnc-3.webp'], [3, 5, 8, 11]),
}


CHEV = {'prev': '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>',
        'next': '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg>'}


def disc_row(lang, items, cls=''):
    """Row of white discs with a photo (or a cut-out that pops out of the disc) and a caption card, in the look of the
    homepage "MANY PRODUCTS – ONE PRODUCTION SYSTEM" banner. More discs than fit → arrows + dots (site.js, [data-drow]).
    items: dicts with href, src, title, sub (optional), mode ('cover' | 'fit' | 'bare'), badge (optional), ext."""
    lis = ''
    for i, it in enumerate(items):
        ext = ' target="_blank" rel="noopener"' if it.get('ext') else ''
        badge = f'<span class="disc-n" data-no-i18n>{e(str(it["badge"]))}</span>' if it.get('badge') is not None else ''
        sub = f'<small>{e(it["sub"])}</small>' if it.get('sub') else ''
        lis += (f'<li class="disc disc--{it.get("mode", "cover")}" style="--i:{i}"><a href="{e(it["href"])}"{ext}>'
                f'<span class="disc-ph"><img src="{e(it["src"])}" alt="" width="360" height="360" loading="lazy"></span>{badge}'
                f'<span class="disc-cap"><b>{e(it["title"])}</b>{sub}</span></a></li>')
    return (f'<div class="drow{(" " + cls) if cls else ""}" data-drow>'
            f'<button type="button" class="drow-arrow prev" aria-label="{e(ui(lang, "Previous"))}" hidden>{CHEV["prev"]}</button>'
            f'<ul class="drow-track">{lis}</ul>'
            f'<button type="button" class="drow-arrow next" aria-label="{e(ui(lang, "Next"))}" hidden>{CHEV["next"]}</button>'
            f'<div class="drow-dots" hidden></div></div>')


def hero_steps(lang):
    """The homepage production-journey row (round photos + caption pills), reused in the service page headers."""
    return '<ol class="hsteps">' + ''.join(
        f'<li><img src="/{e(src)}" width="178" height="178" alt="" loading="lazy">'
        f'<div class="hstep-cap"><h3>{e(tr(lang, h))}</h3><p>{e(tr(lang, p_))}</p></div></li>'
        for src, alt, h, p_ in HOME_STEPS[:4]) + '</ol>'


SERVICE_GALLERY = {
    'services': ['cap-inj-1', 'cap-cnc-1', 'cap-robot-1', 'cap-asm-1', 'cap-inj-3', 'cap-cnc-3', 'cap-robot-3', 'cap-asm-3', 'garden-card-1', 'construction-2'],
    'page:gia-cong-san-xuat-nhua': ['cap-inj-1', 'cap-inj-2', 'cap-robot-1', 'cap-inj-3', 'cap-robot-2', 'cap-inj-5', 'cap-robot-3', 'cap-robot-4', 'cap-asm-2', 'cap-inj-4'],
    'page:san-pham-oem': ['cap-asm-1', 'garden-card-1', 'construction-2', 'cap-asm-2', 'garden-card-3', 'construction-3', 'cap-asm-3', 'garden-card-2', 'construction-1', 'cap-asm-4'],
    'page:thiet-ke-che-tao-khuon-mau': ['cap-cnc-1', 'cap-cnc-2', 'cap-cnc-3', 'mosaic-3-tl', 'cap-cnc-5', 'gallery-01', 'gallery-05', 'step-6'],
}


def photo_wall(lang, nid, label):
    """A bento wall of factory photos (opens in the lightbox) – the capability proof of each service page."""
    out = ''
    for i, k in enumerate(SERVICE_GALLERY.get(nid, [])):
        full = f'/assets/img/full/{k}.webp' if os.path.exists(os.path.join(ROOT, 'assets', 'img', 'full', k + '.webp')) else f'/assets/img/{k}.webp'
        thumb = f'/assets/img/{k}.webp' if re.match(r'cap-|garden-|construction-', k) else full   # the other thumbs are small shaped crops
        out += f'<figure><img src="{thumb}" data-full="{full}" width="960" height="540" alt="{e(home_alt(lang, full))}" loading="lazy"></figure>'
    return f'<div class="pwall" data-lightbox="{e(label)}">{out}</div>' if out else ''


def mold_rows(lang):
    """The homepage MOLD SHOP / TRIALS & APPROVAL rows, translated for a static page."""
    sec = re.search(r'<section class="container mold"[^>]*>(.*?)</section>', _HOME_SRC, re.S)
    if not sec:
        return ''
    out = ''
    for h2, span, rest, img in re.findall(r'<h2>(.*?)</h2>\s*<p><span>(.*?)</span>(.*?)</p>\s*</div>\s*(<img [^>]*>)', sec.group(1), re.S):
        key = html.unescape(re.sub(r'\s*<br[^>]*>\s*', '\n', rest)).strip()
        src = re.search(r'data-full="([^"]+)"', img).group(1)
        out += (f'<article class="mold-row"><div class="mold-panel"><h2>{e(tr(lang, html.unescape(h2)))}</h2>'
                f'<p><span>{e(tr(lang, html.unescape(span)))}</span> {e(tr(lang, key).replace(chr(10), " "))}</p></div>'
                f'<img class="mold-photo" src="/{e(src)}" data-full="/{e(src)}" width="1600" height="900" alt="{e(home_alt(lang, src))}" loading="lazy"></article>')
    return f'<section class="container mold mold--page" data-lightbox="{e(tr(lang, "MOLD SHOP"))}">{out}</section>'


def why_home(lang):
    """The homepage WHY CHOOSE US band itself (same markup + classes, icons and hover), text translated for a static page."""
    sec = re.search(r'<section class="container why".*?</section>', _HOME_SRC, re.S)
    if not sec:
        return ''
    def tx(m):
        raw = m.group(1)
        txt = html.unescape(raw).strip()
        if not txt:
            return m.group(0)
        lead, trail = raw[:len(raw) - len(raw.lstrip())], raw[len(raw.rstrip()):]
        return '>' + lead + e(tr(lang, txt)) + trail + '<'
    body = re.sub(r'>([^<>]+)<', tx, sec.group(0))
    return f'<div class="ab-sec why-wrap">{body}</div>'


def service_card(lang, nid):
    n = NODES[nid]
    p = n.data or {}
    ic, photos, _ = SERVICE_META[nid]
    imgs = [im for s_ in p.get('sections') or [] for im in s_.get('images') or []]
    src = img_src(imgs[0]['src'], 'thumb') if imgs and nid != MOLDING_ID else photos[0]   # molding: the old article opens with a 3D printer
    return (f'<article class="svc-card"><a class="svc-media" href="{e(n.path(lang))}" tabindex="-1" aria-hidden="true"><img src="{e(src)}" alt="" loading="lazy" width="640" height="420"></a>'
            f'<div class="svc-body"><span class="lp-ic">{lu(ic)}</span><h3><a href="{e(n.path(lang))}">{e(t(lang, n.short or n.title))}</a></h3>'
            f'<p>{e(t(lang, p.get("lead")))}</p><a class="more-link" href="{e(n.path(lang))}">{e(ui(lang, "Learn more"))}{icon("arrow")}</a></div></article>')


def render_services(lang, n):
    """OEM services hub + its three service pages, built from the same landing blocks as the About page."""
    p = n.data or {}
    hub = n.id == 'services'
    name = t(lang, p.get('title') or n.title)
    tabs = ''.join(f'<a class="chip{" chip--on" if x == n.id else ""}" href="{e(NODES[x].path(lang))}">{e(ui(lang, "Overview") if x == "services" else t(lang, NODES[x].short or NODES[x].title))}</a>'
                   for x in ['services'] + NODES['services'].children)
    hero_html, bc_ld = hero(lang, n, name, t(lang, p.get('lead')), f'{hero_actions(lang, name.replace(" ", "%20"))}{hero_steps(lang)}')
    hero_html = hero_html.replace('<section class="pg-hero">', '<section class="pg-hero pg-hero--svc">', 1)
    secs = p.get('sections') or []
    body = ''
    if hub:
        cards = ''.join(service_card(lang, c) for c in NODES['services'].children)
        body += f'<section class="ab-sec"><div class="container">{sec_head(ui(lang, "What we offer"), ui(lang, "OEM services"))}<div class="svc-grid">{cards}</div></div></section>'
        faq_idx = [0, 1, 4, 7, 8]
    else:
        ic, photos, faq_idx = SERVICE_META[n.id]
        imgs = [im for s_ in secs for im in s_.get('images') or []]
        # overview = the lead; a section's own paragraphs go under its heading below (sections without bullets, e.g. old hotline notes, are left out)
        copy = (f'<p class="lp-lead">{e(t(lang, p.get("lead")))}</p>'
                f'<p>{e(tr(lang, HOME_WHY[0][1][0]))}</p>' if HOME_WHY else f'<p class="lp-lead">{e(t(lang, p.get("lead")))}</p>')
        copy += f'<div class="lp-inline-cta"><a class="btn-primary btn-q" href="mailto:{EMAIL}?subject={name.replace(" ", "%20")}">{icon("mail")}{e(ui(lang, "Request a Quote"))}</a></div>'
        photos_used = (imgs + photos)[:3]
        molding = n.id == MOLDING_ID
        if molding:
            why_sec = next((s_ for s_ in secs[1:] if s_.get('bullets')), None)
            checks = ''.join(f'<li>{icon("check")}<span>{e(t(lang, b))}</span></li>' for b in (why_sec or {}).get('bullets') or [])
            copy = (f'<p class="lp-lead">{e(t(lang, p.get("lead")))}</p>'
                    + (f'<ul class="lp-checks">{checks}</ul>' if checks else '')
                    + f'<div class="lp-inline-cta"><a class="btn-primary btn-q" href="mailto:{EMAIL}?subject={name.replace(" ", "%20")}">{icon("mail")}{e(ui(lang, "Request a Quote"))}</a>'
                    f'<a class="btn-outline btn-w" href="{WHATSAPP}" target="_blank" rel="noopener">{icon("chat")}{e(ui(lang, "Chat now"))}</a></div>')
            photos_used = MOLDING_PHOTOS
        body += (f'<section class="ab-sec"><div class="container ab-split"><div class="ab-copy">{sec_head(ui(lang, "Overview"), name)}{copy}</div>'
                 f'{mosaic(lang, photos_used, name)}</div></section>')
        # every content section with bullets becomes a card grid (the first one's bullets too)
        k = 0
        for s_ in secs:
            if not s_.get('bullets'):
                continue
            if molding:     # methods as photo cards; the old "why" bullets already sit in the overview checklist
                if k == 0:
                    sub = ' '.join(t(lang, x) for x in s_.get('paragraphs') or [])
                    body += (f'<section class="ab-sec ab-sec--tint"><div class="container">{sec_head(ui(lang, "Capabilities"), t(lang, s_.get("heading")), sub)}'
                             f'{method_cards(lang, s_["bullets"])}</div></section>')
                k += 1
                continue
            tint = ' ab-sec--tint' if k % 2 == 0 else ''
            sub = ' '.join(t(lang, x) for x in s_.get('paragraphs') or [])
            body += (f'<section class="ab-sec{tint}"><div class="container">{sec_head(ui(lang, "Capabilities") if k == 0 else "Hoa An Plastic", t(lang, s_.get("heading")), sub)}'
                     f'{tick_cards(lang, s_["bullets"])}</div></section>')
            k += 1
    stats = lp_stats(lang).replace('class="ab-stats"', 'class="ab-stats lp-stats"', 1)
    wall = photo_wall(lang, n.id, name)
    molding = n.id == MOLDING_ID
    body += (f'<section class="ab-sec{"" if molding else " ab-sec--tint"}"><div class="container">{sec_head(ui(lang, "Inside the factory"), ui(lang, "Capacity you can see"))}'
             f'{stats}{wall}</div></section>')
    if n.id == 'page:thiet-ke-che-tao-khuon-mau':
        body += f'<section class="ab-sec">{mold_rows(lang)}</section>'
    if molding:     # the hero already shows the production journey -> show what we mould instead
        body += (f'<section class="ab-sec ab-sec--tint"><div class="container">{sec_head(ui(lang, "OEM product lines"), ui(lang, "Products made for our partners"))}'
                 f'{oem_lines_block(lang, MOLDING_LINE_PHOTOS)}</div></section>')
    else:
        body += (f'<section class="ab-sec ab-sec--tint"><div class="container">{sec_head(ui(lang, "How we work"), ui(lang, "From drawing to delivery"))}'
                 f'{steps_block(lang)}</div></section>')
    body += why_home(lang)      # homepage WHY CHOOSE US component, reused as is
    if hub:
        body += f'<section class="ab-sec ab-sec--tint"><div class="container">{sec_head(ui(lang, "OEM product lines"), ui(lang, "Products made for our partners"))}{oem_lines_block(lang)}</div></section>'
    else:
        others = ''.join(service_card(lang, c) for c in NODES['services'].children if c != n.id)
        body += f'<section class="ab-sec ab-sec--tint"><div class="container">{sec_head(ui(lang, "OEM services"), ui(lang, "Other services"))}<div class="svc-grid svc-grid--2">{others}</div></div></section>'
    body += f'<section class="ab-sec"><div class="container lp-narrow">{sec_head(ui(lang, "FAQ"), ui(lang, "Questions buyers ask"))}{faq_block(lang, home_faq(lang, faq_idx))}</div></section>'
    title, desc = seo(lang, p, name, t(lang, p.get('lead')))
    imgs = [im for s_ in secs for im in s_.get('images') or []]
    return page_shell(lang, n, title, desc, hero_html + body + cta_band(lang), imgs[0] if imgs else None, [bc_ld])


def render_support(lang, n):
    parts = {x['old']: x for x in n.data.get('parts', [])}
    pol, pay, faq, fb, why = (parts.get(o, {}) for o in ('chinh-sach-khach-hang', 'quy-dinh-thanh-toan', 'cau-hoi-thuong-gap', 'y-kien-dong-gop-', 'ly-do-chon-chung-toi'))
    secs = [('policies', ui(lang, 'Policies')), ('faq', t(lang, faq.get('title')) or ui(lang, 'FAQ')), ('why-us', t(lang, why.get('title'))), ('feedback', t(lang, fb.get('title')))]
    facts = [('clock', e(ui(lang, 'Reply within one business day'))), ('shield-check', e(ui(lang, 'Warranty up to 12 months'))),
             ('refresh-cw', e(ui(lang, '1-for-1 replacement for transport damage')))]
    hero_html, bc_ld = split_hero(lang, n, ui(lang, 'Customer support'), tr(lang,
        'Policies, payment terms, delivery, warranty and answers to common questions.',
        'Chính sách, điều khoản thanh toán, giao hàng, bảo hành và giải đáp các câu hỏi thường gặp.'), facts,
        [('/assets/img/full/visit-11.webp', ui(lang, 'Meeting with customers at Hoa An'), 1600, 900),
         ('/assets/img/full/visit-14.webp', ui(lang, 'Partners at Hoa An'), 1600, 900)], hero_actions(lang))
    subnav = ('<nav class="ab-nav" aria-label="' + e(ui(lang, 'In this section')) + '"><div class="container ab-nav-in"><ul>'
              + ''.join(f'<li><a href="#{a}">{e(lbl)}</a></li>' for a, lbl in secs) + '</ul></div></nav>')
    # policies: payment (with methods), discounts, delivery, warranty
    icons = ['wallet', 'badge-percent', 'truck', 'shield-check']
    methods = next((s_ for s_ in pay.get('sections') or [] if s_.get('bullets')), None)
    cards = ''
    for i, s_ in enumerate(pol.get('sections') or []):
        text = ' '.join(t(lang, x) for x in s_.get('paragraphs') or [])
        text = re.sub(r'^[^:：]{2,30}[:：]\s*', '', text)          # "Payment: …" -> the heading already says it
        text = text[:1].upper() + text[1:]
        extra = ''
        if i == 0 and methods:
            extra = '<ul class="pol-tags">' + ''.join(f'<li>{e(t(lang, b))}</li>' for b in methods['bullets']) + '</ul>'
        cards += f'<li class="pol-card"><span class="lp-ic lp-ic--lg">{lu(icons[i % 4])}</span><h3>{e(t(lang, s_.get("heading")))}</h3><p>{e(text)}</p>{extra}</li>'
    fix = [('message-circle', 'Tell us', 'Send photos, the order number and a short description by email or WhatsApp.'),
           ('clipboard-check', 'We check', 'Our staff review the case and agree the solution with you.'),
           ('refresh-cw', 'Replace 1-for-1', 'Products damaged in transport or installation are replaced 1-for-1 within the warranty period.')]
    fix_html = (f'<div class="fix-band"><h3 class="fix-t">{e(ui(lang, "If a product has a problem"))}</h3><ol class="fix-steps">' + ''.join(
        f'<li><span class="lp-ic">{lu(ic)}</span><div><span class="fix-n" data-no-i18n>{i + 1:02d}</span><h4>{e(ui(lang, h))}</h4><p>{e(ui(lang, p_))}</p></div></li>'
        for i, (ic, h, p_) in enumerate(fix)) + '</ol></div>')
    policies = (f'<section class="ab-sec" id="policies"><div class="container">{sec_head(ui(lang, "Help center"), t(lang, pol.get("title")) or ui(lang, "Policies"), t(lang, pol.get("lead")))}'
                f'<ul class="pol-grid">{cards}</ul>{fix_html}</div></section>')
    pairs = [(t(lang, s_.get('heading')), ' '.join(t(lang, x) for x in s_.get('paragraphs') or [])) for s_ in faq.get('sections') or []]
    pairs += home_faq(lang, [4, 7, 8, 12])
    faq_aside = (f'<aside class="sfaq-side">{sec_head(ui(lang, "FAQ"), t(lang, faq.get("title")), t(lang, faq.get("lead")))}'
                 f'<figure class="sfaq-photo"><img src="/assets/img/full/visit-07.webp" width="1600" height="739" alt="{e(ui(lang, "Meeting with customers at Hoa An"))}" loading="lazy"></figure>'
                 f'<div class="sfaq-ask"><b>{e(ui(lang, "Have another question?"))}</b><p>{e(ui(lang, "Our sales team replies within one business day."))}</p>'
                 f'<div class="help-actions"><a class="btn-primary btn-q" href="mailto:{EMAIL}">{icon("mail")}{e(ui(lang, "Send an email"))}</a>'
                 f'<a class="btn-outline btn-w" href="{WHATSAPP}" target="_blank" rel="noopener">{icon("chat")}{e(ui(lang, "Call or WhatsApp"))}</a></div></div></aside>')
    faq_html = (f'<section class="ab-sec ab-sec--tint" id="faq"><div class="container sfaq-wrap">{faq_aside}'
                f'<div class="sfaq-main">{faq_block(lang, pairs)}</div></div></section>')
    why_pics = ['/assets/img/video-aerial.webp', '/assets/img/inside-5s.jpg', '/assets/img/cap-asm-2.webp']
    cols = ''.join(f'<li class="why-col"><figure class="why-ph"><img src="{why_pics[i % 3]}" width="960" height="540" alt="" loading="lazy"></figure>'
                   f'<h3>{e(t(lang, s_.get("heading")))}</h3>{tick_cards(lang, s_.get("bullets") or [])}</li>' for i, s_ in enumerate(why.get('sections') or []))
    why_html = f'<section class="ab-sec" id="why-us"><div class="container">{sec_head(ui(lang, "Why Hoa An"), t(lang, why.get("title")), t(lang, why.get("lead")))}<ul class="why-cols">{cols}</ul></div></section>'
    fb_html = (f'<section class="ab-sec ab-sec--tint" id="feedback"><div class="container"><div class="help-band"><div><span class="ab-eyebrow">{e(ui(lang, "Still need help?"))}</span>'
               f'<h2 class="ab-title">{e(t(lang, fb.get("title")))}</h2><p>{e(t(lang, fb.get("lead")))} {e(ui(lang, "Our sales team replies within one business day."))}</p></div>'
               f'<div class="help-actions"><a class="btn-primary btn-q" href="mailto:{EMAIL}">{icon("mail")}{e(ui(lang, "Send an email"))}</a>'
               f'<a class="btn-outline btn-w" href="{WHATSAPP}" target="_blank" rel="noopener">{icon("chat")}{e(ui(lang, "Call or WhatsApp"))}</a>'
               f'<a class="btn-outline btn-w" href="{e(NODES["contact"].path(lang))}">{lu("map-pin")}{e(ui(lang, "Contact"))}</a></div></div></div></section>')
    body = hero_html + subnav + policies + faq_html + why_html + fb_html
    faq_ld = {'@type': 'FAQPage', 'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in pairs]}
    return page_shell(lang, n, ui(lang, 'Customer support') + ' | Hoa An Plastic', tr(lang,
        'Hoa An Plastic customer support: payment terms, discounts, delivery, 12-month warranty and FAQs.',
        'Hỗ trợ khách hàng Hòa An Plastic: thanh toán, chiết khấu, giao hàng, bảo hành 12 tháng và câu hỏi thường gặp.'), body, None, [bc_ld, faq_ld])


def render_contact(lang, n):
    p = n.data or {}
    q = 'Khu+cong+nghiep+Khai+Son+Thuan+Thanh+Bac+Ninh'
    maps = f'https://www.google.com/maps/search/?api=1&amp;query={q}'
    facts = [('phone', f'<a href="{WHATSAPP}" target="_blank" rel="noopener" dir="ltr">{PHONE_DISPLAY}</a>'),
             ('mail', f'<a href="mailto:{EMAIL}">{EMAIL}</a>'),
             ('map-pin', e(ui(lang, 'Khai Son Industrial Park, Bac Ninh')))]
    hero_html, bc_ld = split_hero(lang, n, ui(lang, 'Get in touch'), (t(lang, p.get('lead')) or tr(lang,
        'Visit our factories in Bac Ninh or contact our sales team for quotes, samples and factory visits.',
        'Ghé thăm nhà máy tại Bắc Ninh hoặc liên hệ đội ngũ kinh doanh để nhận báo giá, mẫu thử và lịch tham quan nhà máy.')), facts,
        [('/assets/img/full/visit-02.webp', ui(lang, 'Customers visiting the Hoa An factory'), 1600, 1200),
         ('/assets/img/video-flyover-thumb.webp', ui(lang, 'Aerial view of the Hoa An factory'), 480, 270)], hero_actions(lang))
    acts = [
        ('message-circle', ui(lang, 'Call or WhatsApp'), f'<a href="{WHATSAPP}" target="_blank" rel="noopener" dir="ltr">{PHONE_DISPLAY}</a>', ui(lang, 'Mobile / WhatsApp / WeChat'),
         f'<a class="btn-primary btn-q" href="{WHATSAPP}" target="_blank" rel="noopener">{icon("chat")}{e(ui(lang, "Chat now"))}</a>'),
        ('mail', ui(lang, 'Send an email'), f'<a href="mailto:{EMAIL}">{EMAIL}</a>', ui(lang, 'Our sales team replies within one business day.'),
         f'<a class="btn-outline btn-w" href="mailto:{EMAIL}">{icon("mail")}{e(ui(lang, "Request a Quote"))}</a>'),
        ('map-pin', ui(lang, 'Visit our factory'), f'<span>{e(ui(lang, "Factory No. 1"))} · {e(ui(lang, "Factory No. 2"))}</span>', ui(lang, 'Factory visits by appointment in Khai Son Industrial Park, Bac Ninh.'),
         f'<a class="btn-outline btn-w" href="{maps}" target="_blank" rel="noopener">{lu("map-pin")}{e(ui(lang, "Get directions"))}</a>'),
    ]
    cards = ''.join(f'<li class="ct-card"><span class="lp-ic lp-ic--lg">{lu(ic)}</span><h2>{e(h)}</h2><p class="ct-v">{v}</p><p class="ct-note">{e(note)}</p>{btn}</li>'
                    for ic, h, v, note, btn in acts)
    secs = {(s_.get('heading') or {}).get('en'): s_ for s_ in p.get('sections') or []}
    addr = ''.join(f'<li>{lu("map-pin")}<div><b>{e(ui(lang, k))}</b><span>{e(t(lang, v))}</span></div></li>' for k, v in CONTACTS)
    loc = secs.get('Locations')
    if loc:
        addr += ''.join(f'<li>{lu("building-2")}<div><span>{e(t(lang, b))}</span></div></li>' for b in loc.get('bullets') or [] if 'Hanoi' in (b.get('en') or ''))
    team = secs.get('Sales team')
    team_html = (f'<div class="ct-box"><h3>{e(t(lang, team.get("heading")))}</h3><ul class="ct-list">' + ''.join(
        f'<li>{lu("phone")}<span>{e(t(lang, b))}</span></li>' for b in team.get('bullets') or []) + '</ul></div>') if team else ''
    quote_q = home_faq(lang, [4])
    quote_html = (f'<div class="ct-box ct-box--tint"><h3>{e(ui(lang, "What to include in your request"))}</h3><p>{e(quote_q[0][1])}</p></div>') if quote_q else ''
    steps = [('/assets/img/full/visit-13.webp', 'Welcome at the factory', 'Our team welcomes you at Khai Son Industrial Park, Bac Ninh.'),
             ('/assets/img/full/gallery-01.webp', 'Walk the production floor', 'See the mold shop, injection machines, robots and quality checks in action.'),
             ('/assets/img/full/visit-04.webp', 'Technical meeting', 'Review drawings, samples and the production plan with our engineers and sales team.')]
    visit_html = (f'<section class="ab-sec ct-visit"><div class="container">{sec_head(ui(lang, "Visit our factory"), ui(lang, "Meet us at the factory"), ui(lang, "Customers and partners are welcome to see our production lines in person, by appointment."))}'
                  '<ol class="vst-steps">' + ''.join(
                      f'<li><figure><img src="{src}" width="1600" height="900" alt="" loading="lazy"></figure><div class="vst-body"><span class="vst-n" data-no-i18n>{i + 1:02d}</span>'
                      f'<h3>{e(ui(lang, h))}</h3><p>{e(ui(lang, p_))}</p></div></li>' for i, (src, h, p_) in enumerate(steps)) + '</ol>'
                  f'<div class="vst-foot"><a class="btn-primary btn-q" href="mailto:{EMAIL}?subject=Factory%20visit">{lu("calendar-check")}{e(ui(lang, "Book a factory visit"))}</a>'
                  f'<a class="btn-outline btn-w" href="{e(home_path(lang))}#factory-tour">{icon("arrow")}{e(tr(lang, "View factory tour"))}</a></div></div></section>')
    body = hero_html + f'''<section class="ab-sec ct-top"><div class="container"><ul class="ct-cards">{cards}</ul></div></section>
<section class="ab-sec ab-sec--tint"><div class="container ct-grid">
  <div>{sec_head(ui(lang, 'Contact details'), ui(lang, 'Find us'))}<ul class="ct-addr">{addr}</ul>{team_html}{quote_html}</div>
  <div class="ct-map"><iframe title="{e(ui(lang, 'Find us'))}" src="https://www.google.com/maps?q={q}&amp;output=embed&amp;hl={lang}" loading="lazy" referrerpolicy="no-referrer-when-downgrade"></iframe>
  <a class="more-link" href="{maps}" target="_blank" rel="noopener">{e(ui(lang, 'Open in Google Maps'))}{icon('arrow')}</a></div>
</div></section>
''' + visit_html
    lb = dict(ORG_LD, **{'@type': 'LocalBusiness', '@id': SITE + '/#factory', 'image': SITE + '/assets/img/intro-factory.webp',
                         'address': {'@type': 'PostalAddress', 'streetAddress': 'Lot V.8, Khai Son Industrial Park', 'addressLocality': 'Bac Ninh', 'addressCountry': 'VN'}})
    return page_shell(lang, n, ui(lang, 'Contact') + ' | Hoa An Plastic', tr(lang,
        'Contact Hoa An Plastic: factories in Khai Son Industrial Park, Bac Ninh. Phone/WhatsApp +84 347 277 288, email partners@hoaangroup.com.',
        'Liên hệ Hòa An Plastic: nhà máy tại KCN Khai Sơn, Bắc Ninh. Điện thoại/WhatsApp +84 347 277 288, email partners@hoaangroup.com.'), body, None, [bc_ld, lb])


def render_newslist(lang, n):
    """News: magazine top (one lead story + four headlines), then one row per topic (all news) or a grid (one topic)."""
    cat = n.data.get('cat') if n.kind == 'newslist' else None
    name = t(lang, n.title)
    lead_txt = tr(lang, 'News, internal stories and plastics know-how from Hoa An Plastic, Bac Ninh, Vietnam.',
                  'Tin tức, hoạt động nội bộ và kiến thức về nhựa từ Hòa An Plastic, Bắc Ninh.')
    lists = NEWS_LISTS
    counts = {x: len(news_items(NODES[x].data.get('cat') if x != 'news' else None)) for x in lists}
    tabs = ''.join(f'<a class="chip{" chip--on" if x == n.id else ""}" href="{e(NODES[x].path(lang))}">{e(ui(lang, "All news") if x == "news" else t(lang, NODES[x].title))}<span data-no-i18n>{counts[x]}</span></a>'
                   for x in lists)
    items = news_items(cat)
    hero_html, bc_ld = hero(lang, n, name, lead_txt, f'<div class="chips">{tabs}</div>', plain=True)   # sub-page header look, one colour (no red half)
    top = ''
    if items:
        a = items[0]
        # right column = the homepage "LATEST NEWS" list (bar-title + post-list/post markup and styles from styles.css)
        side = ''.join(f'<li class="post"><a class="post-thumb" href="{e(x.path(lang))}" tabindex="-1" aria-hidden="true">{news_media(lang, x, "thumb", 440, 300)}</a>'
                       f'<div class="post-body">{news_meta(lang, x, read=False)}<h3><a href="{e(x.path(lang))}">{e(t(lang, x.title))}</a></h3>'
                       f'<p>{e(t(lang, x.data.get("lead")))}</p></div></li>' for x in items[1:4])
        top = (f'<div class="nmag"><article class="nfeat nfeat--mag"><a class="nfeat-media" href="{e(a.path(lang))}" tabindex="-1" aria-hidden="true">{news_media(lang, a, "full", 960, 640)}</a>'
               f'<div class="nfeat-body">{news_meta(lang, a)}<h2><a href="{e(a.path(lang))}">{e(t(lang, a.title))}</a></h2><p>{e(t(lang, a.data.get("lead")))}</p>'
               f'<a class="more-link" href="{e(a.path(lang))}">{e(ui(lang, "Read more"))}{icon("arrow")}</a></div></article>'
               + (f'<aside class="nmag-side news-main"><h2 class="bar-title">{e(HOME_DICT.get(lang, {}).get("LATEST NEWS") or ("LATEST NEWS" if lang == "en" else ui(lang, "Latest news").upper()))}</h2><ul class="post-list">{side}</ul></aside>' if side else '') + '</div>')
    rows = ''
    if n.id == 'news':
        for x in lists[1:]:
            its = news_items(NODES[x].data.get('cat'))
            if not its:
                continue
            rows += (f'<section class="nrow"><div class="nrow-h"><h2 class="ab-title">{e(t(lang, NODES[x].title))}</h2>'
                     f'<a class="more-link" href="{e(NODES[x].path(lang))}">{e(ui(lang, "View all"))} · <span data-no-i18n>{len(its)}</span>{icon("arrow")}</a></div>'
                     f'<div class="ngrid ngrid--4">{"".join(news_card(lang, y) for y in its[:4])}</div></section>')
    else:
        rest = items[5:]
        if rest:
            rows = (f'<section class="nrow"><div class="nrow-h"><h2 class="ab-title">{e(ui(lang, "More articles"))}</h2></div>'
                    f'<div class="ngrid ngrid--4">{"".join(news_card(lang, y) for y in rest)}</div></section>')
    body = hero_html + f'<section class="ab-sec nlist"><div class="container">{top}{rows}</div></section>\n' + cta_band(lang)
    return page_shell(lang, n, name + ' | Hoa An Plastic', lead_txt, body, None, [bc_ld])


RENDER = {'product': render_product, 'category': render_category, 'oemline': render_oemline, 'page': render_page, 'hub': render_page,
          'newslist': render_newslist, 'article': render_article, 'support': render_support, 'contact': render_contact}


# ---------------------------------------------------------------- write
def out_path(path):
    return os.path.join(ROOT, path.strip('/'), 'index.html')


def clean_old_output():
    """Remove previously generated folders (listed in .generated) so renamed pages do not linger."""
    lst = os.path.join(ROOT, '.generated')
    if os.path.exists(lst):
        for d in open(lst, encoding='utf-8').read().split():
            p = os.path.join(ROOT, d)
            if os.path.isdir(p) and d and not d.startswith(('assets', 'content', 'tools', 'documents', '.')):
                shutil.rmtree(p)


def main():
    clean_old_output()
    written, tops = 0, set()
    for lang in LANGS:
        for nid, n in NODES.items():
            if n.kind == 'anchor':
                continue
            if nid == 'about':
                htmls = render_about(lang, n)
            elif nid == 'products':
                htmls = render_products_hub(lang, n)
            elif nid == 'news':
                htmls = render_newslist(lang, n)
            elif nid == 'services' or n.parent == 'services':
                htmls = render_services(lang, n)
            else:
                htmls = RENDER[n.kind](lang, n)
            fp = out_path(n.path(lang))
            os.makedirs(os.path.dirname(fp), exist_ok=True)
            open(fp, 'w', encoding='utf-8').write(htmls)
            tops.add(n.path(lang).strip('/').split('/')[0])
            written += 1
    open(os.path.join(ROOT, '.generated'), 'w', encoding='utf-8').write('\n'.join(sorted(tops)) + '\n')

    write_home_menu()
    write_home_mv()
    write_search_index()
    # homepage links (<a data-page="id">) follow the homepage language: emit their paths per language
    home = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    ids = sorted(set(re.findall(r'data-page="([^"]+)"', home)))
    routes = {i: {l: NODES[i].path(l) for l in LANGS} for i in ids if i in NODES}
    open(os.path.join(ROOT, 'assets', 'js', 'routes.js'), 'w', encoding='utf-8').write(
        '/* generated by tools/build.py */\nwindow.HA_ROUTES=' + json.dumps(routes, ensure_ascii=False, separators=(',', ':')) + ';\n')

    # sitemap with hreflang alternates (homepage + every generated page)
    urls = []
    home_alts = ''.join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{SITE}/?lang={l}"/>' for l in LANGS)
    urls.append(f'<url><loc>{SITE}/</loc><lastmod>{TODAY}</lastmod><priority>1.0</priority>{home_alts}</url>')
    for n in NODES.values():
        if n.kind == 'anchor':
            continue
        alts = ''.join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{e(n.url(l))}"/>' for l in LANGS) + f'<xhtml:link rel="alternate" hreflang="x-default" href="{e(n.url("vi"))}"/>'
        pr = {'product': '0.7', 'category': '0.8', 'hub': '0.8', 'article': '0.6'}.get(n.kind, '0.6')
        for l in LANGS:
            urls.append(f'<url><loc>{e(n.url(l))}</loc><lastmod>{TODAY}</lastmod><priority>{pr}</priority>{alts}</url>')
    open(os.path.join(ROOT, 'sitemap.xml'), 'w', encoding='utf-8').write(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + '\n'.join(urls) + '\n</urlset>\n')
    open(os.path.join(ROOT, 'robots.txt'), 'w', encoding='utf-8').write(f'User-agent: *\nAllow: /\nDisallow: /documents/\nDisallow: /tools/\nDisallow: /content/\n\nSitemap: {SITE}/sitemap.xml\n')

    # vercel.json: 301 from every old .html URL to its new Vietnamese page
    vp = os.path.join(ROOT, 'vercel.json')
    cfg = json.load(open(vp, encoding='utf-8'))
    cfg['redirects'] = [{'source': f'/{old}.html', 'destination': dest, 'permanent': True} for old, dest in sorted(REDIRECTS.items())]
    cfg['redirects'].append({'source': '/index.html', 'destination': '/', 'permanent': True})
    open(vp, 'w', encoding='utf-8').write(json.dumps(cfg, ensure_ascii=False, indent=2) + '\n')

    # translation bookkeeping
    os.makedirs(os.path.join(CONTENT, 'i18n'), exist_ok=True)
    json.dump(sorted(KEYS), open(os.path.join(CONTENT, 'i18n', '_keys.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    json.dump({l: sorted(v) for l, v in MISSING.items()}, open(os.path.join(CONTENT, 'i18n', '_missing.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    miss = {l: len(v) for l, v in MISSING.items()}
    print(f'{written} pages, {len(NODES)} per language, {len(REDIRECTS)} redirects, {len(KEYS)} strings; missing: {miss}')


if __name__ == '__main__':
    main()
