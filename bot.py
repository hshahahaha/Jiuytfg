#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TikTok Share Bot V9 - بوت تيليجرام لزيادة مشاركات تيكتوك
محدث مع Sessions صالحة وطريقة إرسال محسنة
"""

import os
import re
import time
import random
import hashlib
import requests
import asyncio
import logging
import json
import threading
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters, ContextTypes

# إعداد التسجيل
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# توكن البوت
BOT_TOKEN = os.getenv("BOT_TOKEN", "8198448737:AAHDbpvUi78XD4Xc9N9QwC-slDyyUw9-Jnw")

# تعطيل تحذيرات SSL
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class Gorgon:
    """توليد توقيعات X-Gorgon و X-Khronos"""
    
    def __init__(self, params: str, data: str, cookies: str, unix: int):
        self.unix = unix
        self.params = params
        self.data = data
        self.cookies = cookies
    
    def hash(self, data: str) -> str:
        try:
            return hashlib.md5(data.encode()).hexdigest()
        except:
            return hashlib.md5(data).hexdigest()
    
    def get_base_string(self) -> str:
        base_str = self.hash(self.params)
        base_str = base_str + self.hash(self.data) if self.data else base_str + '0' * 32
        base_str = base_str + self.hash(self.cookies) if self.cookies else base_str + '0' * 32
        return base_str
    
    def get_value(self) -> dict:
        base_str = self.get_base_string()
        return self.encrypt(base_str)
    
    def encrypt(self, data: str) -> dict:
        unix = self.unix
        length = 20
        key = [223, 119, 185, 64, 185, 155, 132, 131, 209, 185, 
               203, 209, 247, 194, 185, 133, 195, 208, 251, 195]
        
        param_list = []
        for i in range(0, 12, 4):
            temp = data[8 * i:8 * (i + 1)]
            for j in range(4):
                H = int(temp[j * 2:(j + 1) * 2], 16)
                param_list.append(H)
        
        param_list.extend([0, 6, 11, 28])
        H = int(hex(unix), 16)
        param_list.append((H & 4278190080) >> 24)
        param_list.append((H & 16711680) >> 16)
        param_list.append((H & 65280) >> 8)
        param_list.append((H & 255) >> 0)
        
        eor_result_list = []
        for (A, B) in zip(param_list, key):
            eor_result_list.append(A ^ B)
        
        for i in range(length):
            C = self.reverse(eor_result_list[i])
            D = eor_result_list[(i + 1) % length]
            E = C ^ D
            F = self.rbit_algorithm(E)
            H = (F ^ 4294967295 ^ length) & 255
            eor_result_list[i] = H
        
        result = ''
        for param in eor_result_list:
            result += self.hex_string(param)
        
        return {
            'X-Gorgon': '0404b0d30000' + result,
            'X-Khronos': str(unix)
        }
    
    def rbit_algorithm(self, num):
        result = ''
        tmp_string = bin(num)[2:]
        while len(tmp_string) < 8:
            tmp_string = '0' + tmp_string
        for i in range(0, 8):
            result = result + tmp_string[7 - i]
        return int(result, 2)
    
    def hex_string(self, num):
        tmp_string = hex(num)[2:]
        if len(tmp_string) < 2:
            tmp_string = '0' + tmp_string
        return tmp_string
    
    def reverse(self, num):
        tmp_string = self.hex_string(num)
        return int(tmp_string[1:] + tmp_string[:1], 16)


class ProxyManager:
    """مدير البروكسيات"""
    
    def __init__(self):
        self.proxies = []
        self.failed_count = 0
        self._lock = threading.Lock()
    
    def parse_proxy(self, proxy_str: str) -> dict:
        try:
            proxy_str = proxy_str.strip()
            parts = proxy_str.split(':')
            if len(parts) >= 4:
                return {
                    'ip': parts[0],
                    'port': parts[1],
                    'user': parts[2],
                    'pass': ':'.join(parts[3:]),
                    'raw': proxy_str
                }
            elif len(parts) == 2:
                return {
                    'ip': parts[0],
                    'port': parts[1],
                    'user': None,
                    'pass': None,
                    'raw': proxy_str
                }
        except:
            pass
        return None
    
    def get_proxy_url(self, proxy: dict) -> dict:
        if proxy['user'] and proxy['pass']:
            url = f"http://{proxy['user']}:{proxy['pass']}@{proxy['ip']}:{proxy['port']}"
        else:
            url = f"http://{proxy['ip']}:{proxy['port']}"
        return {'http': url, 'https': url}
    
    def add_proxy(self, proxy_str: str) -> tuple:
        proxy = self.parse_proxy(proxy_str)
        if not proxy:
            return (False, "❌ صيغة خاطئة!\n\nاستخدم: `IP:PORT:USER:PASS`")
        
        with self._lock:
            for p in self.proxies:
                if p['ip'] == proxy['ip'] and p['port'] == proxy['port']:
                    return (False, "⚠️ البروكسي موجود مسبقاً!")
            self.proxies.append(proxy)
        
        return (True, f"✅ تمت الإضافة!\n\n🌐 `{proxy['ip']}:{proxy['port']}`\n📦 المجموع: {len(self.proxies)}")
    
    def remove_proxy(self, proxy: dict):
        with self._lock:
            self.proxies = [p for p in self.proxies if not (p['ip'] == proxy['ip'] and p['port'] == proxy['port'])]
            self.failed_count += 1
    
    def get_random_proxy(self) -> dict:
        with self._lock:
            if self.proxies:
                return random.choice(self.proxies)
        return None
    
    def get_stats(self) -> str:
        with self._lock:
            active = len(self.proxies)
        
        text = f"📊 *إحصائيات البروكسيات:*\n\n"
        text += f"✅ شغالة: {active}\n"
        text += f"❌ فشلت: {self.failed_count}\n"
        
        with self._lock:
            if self.proxies:
                text += f"\n*القائمة:*\n"
                for i, p in enumerate(self.proxies[:10], 1):
                    text += f"{i}. `{p['ip']}:{p['port']}`\n"
        
        return text
    
    def clear_all(self):
        with self._lock:
            self.proxies = []
            self.failed_count = 0


class TikTokShareEngine:
    """محرك مشاركات تيكتوك المحسن V2"""
    
    def __init__(self, proxy_manager: ProxyManager):
        self.proxy_manager = proxy_manager
        self.session_errors = {}
        
        # الحسابات الصالحة فقط (5 حسابات)
        self.accounts = [
            {
                "session_id": "89845b2e5b6b8fd1211a3311a9111d28",
                "user_id": "313287288795504640",
                "username": "agus_plantabaja"
            },
            {
                "session_id": "f435bff62869a47e51ca7c262ef961f6",
                "user_id": "7459087661242139656",
                "username": "aqngfsnt0ef"
            },
            {
                "session_id": "fcfe941923f72b043aa530477631a7da",
                "user_id": "6891382117931336709",
                "username": "lpzsx.fds"
            },
            {
                "session_id": "7fc6af6ad17ce30d4266d43e23205ebc",
                "user_id": "7250647321838175238",
                "username": "xxxzeww3"
            },
            {
                "session_id": "e3ac9ab8886c0e031ca3e0724227740e",
                "user_id": "7163634145918436357",
                "username": "تقئ"
            },
        ]
        
        # أجهزة متنوعة
        self.devices = [
            {"model": "SM-S908E", "brand": "samsung", "os": "13", "dpi": "480", "resolution": "1440*3200"},
            {"model": "SM-G998B", "brand": "samsung", "os": "13", "dpi": "420", "resolution": "1440*3200"},
            {"model": "Pixel 7 Pro", "brand": "google", "os": "14", "dpi": "512", "resolution": "1440*3120"},
            {"model": "2201116SG", "brand": "xiaomi", "os": "13", "dpi": "440", "resolution": "1220*2712"},
            {"model": "CPH2449", "brand": "oppo", "os": "13", "dpi": "480", "resolution": "1080*2400"},
        ]
        
        # نقاط نهاية API متعددة
        self.endpoints = [
            "https://api16-normal-c-useast1a.tiktokv.com",
            "https://api16-normal-c-useast2a.tiktokv.com",
            "https://api16-va.tiktokv.com",
            "https://api19-va.tiktokv.com",
            "https://api22-normal-c-useast2a.tiktokv.com",
        ]
        
        # إصدارات التطبيق
        self.app_versions = [
            {"version": "350103", "manifest": "2023501030"},
            {"version": "340205", "manifest": "2023402050"},
            {"version": "330106", "manifest": "2023301060"},
        ]
        
        self.account_index = 0
    
    def extract_video_id(self, url: str) -> str:
        """استخراج معرف الفيديو من الرابط"""
        # البحث عن ID مباشرة
        match = re.findall(r'(\d{18,19})', url)
        if match:
            return match[0]
        
        # تتبع الرابط المختصر
        try:
            headers = {
                'User-Agent': 'Mozilla/5.0 (Linux; Android 13; SM-G998B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36'
            }
            response = requests.head(url, allow_redirects=True, timeout=10, headers=headers)
            match = re.findall(r'(\d{18,19})', response.url)
            if match:
                return match[0]
        except:
            pass
        
        return None
    
    def generate_device_id(self):
        return ''.join([str(random.randint(0, 9)) for _ in range(19)])
    
    def generate_uuid(self):
        return ''.join(random.choices('0123456789abcdef', k=32))
    
    def get_next_account(self):
        account = self.accounts[self.account_index]
        self.account_index = (self.account_index + 1) % len(self.accounts)
        return account
    
    def send_share(self, video_id: str, retry_count: int = 0) -> dict:
        """إرسال طلب مشاركة محسن"""
        proxy_used = None
        max_retries = 3
        
        try:
            account = self.get_next_account()
            device = random.choice(self.devices)
            endpoint = random.choice(self.endpoints)
            app_ver = random.choice(self.app_versions)
            
            device_id = self.generate_device_id()
            iid = self.generate_device_id()
            openudid = self.generate_uuid()[:16]
            uuid = self.generate_uuid()
            ts = int(time.time())
            
            # بناء المعاملات
            params = (
                f"device_id={device_id}"
                f"&iid={iid}"
                f"&device_type={device['model']}"
                f"&device_brand={device['brand']}"
                f"&os_version={device['os']}"
                f"&openudid={openudid}"
                f"&uuid={uuid}"
                f"&app_name=musical_ly"
                f"&version_code={app_ver['version']}"
                f"&manifest_version_code={app_ver['manifest']}"
                f"&device_platform=android"
                f"&resolution={device['resolution']}"
                f"&dpi={device['dpi']}"
                f"&aid=1233"
                f"&ts={ts}"
                f"&_rticket={ts*1000}"
                f"&channel=googleplay"
                f"&ac=wifi"
                f"&sys_region=US"
                f"&app_language=en"
                f"&language=en"
                f"&timezone_name=America/New_York"
                f"&timezone_offset=-18000"
            )
            
            # بيانات المشاركة
            payload = f"item_id={video_id}&share_delta=1"
            cookie = f"sessionid={account['session_id']}"
            
            # توليد التوقيعات
            sig = Gorgon(params=params, data=payload, cookies=cookie, unix=ts).get_value()
            x_ss_stub = hashlib.md5(payload.encode()).hexdigest().upper()
            
            headers = {
                'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
                'User-Agent': f'com.zhiliaoapp.musically/{app_ver["manifest"]} (Linux; U; Android {device["os"]}; en_US; {device["model"]}; Build/TP1A.220624.014; Cronet/TTNetVersion:b4d74d15 2023-04-21 QuicVersion:0144d358 2023-03-10)',
                'X-Gorgon': sig['X-Gorgon'],
                'X-Khronos': sig['X-Khronos'],
                'X-SS-Stub': x_ss_stub,
                'X-Tt-Token': account['session_id'],
                'Cookie': cookie,
                'Accept-Encoding': 'gzip, deflate',
                'X-SS-REQ-TICKET': str(ts * 1000),
                'sdk-version': '2',
                'passport-sdk-version': '19',
            }
            
            # استخدام بروكسي
            proxy_used = self.proxy_manager.get_random_proxy()
            proxies = None
            if proxy_used:
                proxies = self.proxy_manager.get_proxy_url(proxy_used)
            
            # إرسال الطلب
            response = requests.post(
                f"{endpoint}/aweme/v1/aweme/stats/?{params}",
                data=payload,
                headers=headers,
                proxies=proxies,
                verify=False,
                timeout=20
            )
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    status_code = data.get('status_code', -1)
                    
                    if status_code == 0 or 'log_pb' in data:
                        self.session_errors[account['username']] = 0
                        return {
                            "success": True, 
                            "account": account['username'], 
                            "error": None, 
                            "proxy": proxy_used
                        }
                    elif status_code in [8, 2483, 2154, 9]:
                        # Session منتهي أو مشكلة في الحساب
                        self.session_errors[account['username']] = self.session_errors.get(account['username'], 0) + 1
                        return {
                            "success": False, 
                            "account": account['username'], 
                            "error": f"Session Error ({status_code})", 
                            "proxy": proxy_used,
                            "session_error": True
                        }
                    else:
                        return {
                            "success": False, 
                            "account": account['username'], 
                            "error": f"Code: {status_code}", 
                            "proxy": proxy_used
                        }
                except json.JSONDecodeError:
                    # قد يكون نجاح بدون JSON
                    return {
                        "success": True, 
                        "account": account['username'], 
                        "error": None, 
                        "proxy": proxy_used
                    }
            else:
                return {
                    "success": False, 
                    "account": account['username'], 
                    "error": f"HTTP {response.status_code}", 
                    "proxy": proxy_used
                }
                
        except requests.exceptions.ProxyError:
            if proxy_used:
                self.proxy_manager.remove_proxy(proxy_used)
            if retry_count < max_retries:
                return self.send_share(video_id, retry_count + 1)
            return {"success": False, "account": "N/A", "error": "Proxy Error", "proxy": proxy_used}
        
        except requests.exceptions.Timeout:
            if retry_count < max_retries:
                return self.send_share(video_id, retry_count + 1)
            return {"success": False, "account": "N/A", "error": "Timeout", "proxy": proxy_used}
        
        except requests.exceptions.ConnectionError:
            if retry_count < max_retries:
                time.sleep(1)
                return self.send_share(video_id, retry_count + 1)
            return {"success": False, "account": "N/A", "error": "Connection Error", "proxy": proxy_used}
        
        except Exception as e:
            logger.error(f"Share error: {e}")
            return {"success": False, "account": "N/A", "error": str(e)[:30], "proxy": proxy_used}


# إنشاء المدير والمحرك
proxy_manager = ProxyManager()
engine = TikTokShareEngine(proxy_manager)

# تخزين جلسات المستخدمين
user_sessions = {}


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """أمر البداية"""
    welcome_text = """
🎬 *بوت مشاركات تيكتوك V9*

📌 *الاستخدام:*
1️⃣ أرسل رابط فيديو تيكتوك
2️⃣ اضغط "▶️ تشغيل"
3️⃣ اضغط "⏹ إيقاف" للتوقف

📋 *الأوامر:*
/start - القائمة الرئيسية
/stop - إيقاف المشاركات
/status - حالة الحسابات
/addproxy - إضافة بروكسي
/proxies - قائمة البروكسيات
/clearproxies - حذف البروكسيات

👥 *الحسابات:* 5 حسابات نشطة
⏱ *التأخير:* 5 ثواني

✅ أرسل رابط الفيديو للبدء!
"""
    await update.message.reply_text(welcome_text, parse_mode='Markdown')


async def stop_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """إيقاف المشاركات"""
    user_id = update.effective_user.id
    
    if user_id in user_sessions and user_sessions[user_id].get('running'):
        user_sessions[user_id]['running'] = False
        await update.message.reply_text("⏹ *تم الإيقاف!*", parse_mode='Markdown')
    else:
        await update.message.reply_text("❌ لا توجد مشاركات قيد التشغيل.", parse_mode='Markdown')


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """حالة الحسابات"""
    status_text = "📊 *حالة الحسابات:*\n\n"
    
    for i, account in enumerate(engine.accounts, 1):
        errors = engine.session_errors.get(account['username'], 0)
        if errors > 5:
            status_text += f"{i}. `{account['username']}` ⚠️\n"
        else:
            status_text += f"{i}. `{account['username']}` ✅\n"
    
    status_text += f"\n👥 المجموع: {len(engine.accounts)}"
    status_text += f"\n🌐 البروكسيات: {len(proxy_manager.proxies)}"
    
    await update.message.reply_text(status_text, parse_mode='Markdown')


async def addproxy_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """إضافة بروكسي"""
    if context.args:
        proxy_str = ' '.join(context.args)
        success, msg = proxy_manager.add_proxy(proxy_str)
        await update.message.reply_text(msg, parse_mode='Markdown')
    else:
        await update.message.reply_text(
            "📝 *إضافة بروكسي:*\n\n"
            "`/addproxy IP:PORT:USER:PASS`\n\n"
            "*مثال:*\n"
            "`/addproxy 1.2.3.4:8080:user:pass`",
            parse_mode='Markdown'
        )


async def proxies_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """قائمة البروكسيات"""
    stats = proxy_manager.get_stats()
    await update.message.reply_text(stats, parse_mode='Markdown')


async def clearproxies_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """حذف البروكسيات"""
    proxy_manager.clear_all()
    await update.message.reply_text("🗑 *تم حذف جميع البروكسيات!*", parse_mode='Markdown')


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة الرسائل"""
    text = update.message.text
    user_id = update.effective_user.id
    
    if 'tiktok.com' in text or 'tiktok' in text.lower():
        video_id = engine.extract_video_id(text)
        
        if not video_id:
            await update.message.reply_text("❌ *لم يتم العثور على الفيديو!*", parse_mode='Markdown')
            return
        
        if user_id in user_sessions:
            user_sessions[user_id]['running'] = False
        
        user_sessions[user_id] = {
            'video_id': video_id,
            'running': False,
            'success': 0,
            'fails': 0,
            'total': 0,
        }
        
        keyboard = [[
            InlineKeyboardButton("▶️ تشغيل", callback_data=f"start_{video_id}"),
            InlineKeyboardButton("❌ إلغاء", callback_data="cancel")
        ]]
        
        proxy_info = f"🌐 {len(proxy_manager.proxies)} بروكسي" if proxy_manager.proxies else "⚠️ بدون بروكسي"
        
        await update.message.reply_text(
            f"🎬 *الفيديو جاهز!*\n\n"
            f"📌 ID: `{video_id}`\n"
            f"{proxy_info}\n\n"
            f"اضغط *تشغيل* للبدء:",
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup(keyboard)
        )


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """معالجة الأزرار"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    data = query.data
    
    if data == "cancel":
        if user_id in user_sessions:
            user_sessions[user_id]['running'] = False
        await query.edit_message_text("❌ *تم الإلغاء.*", parse_mode='Markdown')
        return
    
    if data == "stop_shares":
        if user_id in user_sessions:
            user_sessions[user_id]['running'] = False
        return
    
    if data.startswith("start_"):
        video_id = data.replace("start_", "")
        
        if user_id not in user_sessions:
            await query.edit_message_text("❌ *انتهت الجلسة!*", parse_mode='Markdown')
            return
        
        user_sessions[user_id]['running'] = True
        user_sessions[user_id]['success'] = 0
        user_sessions[user_id]['fails'] = 0
        user_sessions[user_id]['total'] = 0
        
        keyboard = [[InlineKeyboardButton("⏹ إيقاف", callback_data="stop_shares")]]
        
        status_msg = await query.edit_message_text(
            f"🚀 *جاري الإرسال...*\n\n"
            f"📌 `{video_id}`\n"
            f"✅ نجاح: 0\n"
            f"❌ فشل: 0\n"
            f"📊 المجموع: 0",
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        
        asyncio.create_task(share_loop(user_id, video_id, status_msg))


async def share_loop(user_id: int, video_id: str, status_msg):
    """حلقة إرسال المشاركات"""
    
    last_update = time.time()
    consecutive_fails = 0
    
    while user_id in user_sessions and user_sessions[user_id].get('running', False):
        try:
            result = engine.send_share(video_id)
            
            session = user_sessions[user_id]
            session['total'] += 1
            
            if result['success']:
                session['success'] += 1
                consecutive_fails = 0
            else:
                session['fails'] += 1
                consecutive_fails += 1
            
            # إيقاف إذا فشل 30 مرة متتالية
            if consecutive_fails >= 30:
                session['running'] = False
                break
            
            # تحديث الرسالة كل ثانية
            if time.time() - last_update >= 1:
                last_update = time.time()
                
                rate = (session['success'] / session['total'] * 100) if session['total'] > 0 else 0
                
                status_text = (
                    f"🚀 *جاري الإرسال...*\n\n"
                    f"📌 `{video_id}`\n"
                    f"✅ نجاح: {session['success']}\n"
                    f"❌ فشل: {session['fails']}\n"
                    f"📊 المجموع: {session['total']}\n"
                    f"📈 النسبة: {rate:.1f}%\n"
                    f"🌐 بروكسي: {len(proxy_manager.proxies)}\n\n"
                    f"⏱ {datetime.now().strftime('%H:%M:%S')}"
                )
                
                keyboard = [[InlineKeyboardButton("⏹ إيقاف", callback_data="stop_shares")]]
                
                try:
                    await status_msg.edit_text(
                        status_text,
                        parse_mode='Markdown',
                        reply_markup=InlineKeyboardMarkup(keyboard)
                    )
                except:
                    pass
            
            await asyncio.sleep(5)
            
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"Loop error: {e}")
            await asyncio.sleep(2)
    
    # رسالة النهاية
    if user_id in user_sessions:
        session = user_sessions[user_id]
        rate = (session['success'] / session['total'] * 100) if session['total'] > 0 else 0
        
        final_text = (
            f"⏹ *تم الإيقاف!*\n\n"
            f"✅ نجاح: {session['success']}\n"
            f"❌ فشل: {session['fails']}\n"
            f"📊 المجموع: {session['total']}\n"
            f"📈 النسبة: {rate:.1f}%"
        )
        
        try:
            await status_msg.edit_text(final_text, parse_mode='Markdown')
        except:
            pass


def main():
    """تشغيل البوت"""
    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .read_timeout(30)
        .write_timeout(30)
        .connect_timeout(30)
        .build()
    )
    
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("stop", stop_command))
    application.add_handler(CommandHandler("status", status_command))
    application.add_handler(CommandHandler("addproxy", addproxy_command))
    application.add_handler(CommandHandler("proxies", proxies_command))
    application.add_handler(CommandHandler("clearproxies", clearproxies_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_handler(CallbackQueryHandler(button_callback))
    
    logger.info("Bot V9 started!")
    application.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
