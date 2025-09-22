# -*- coding: utf-8 -*-

import logging
import os
import re
import time
import yt_dlp
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackContext, filters

# إعدادات التسجيل لعرض الأخطاء في حال حدوثها
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO
)
logger = logging.getLogger(__name__)

# ------------------- الإعدادات الهامة ------------------- #

# تعديل مهم: سيتم الآن قراءة التوكن من إعدادات السيرفر بدلاً من كتابته هنا
# هذا أكثر أماناً وضروري لعملية الاستضافة
BOT_TOKEN = os.getenv('BOT_TOKEN')

# استبدل 'YOUR_CHANNEL_USERNAME' بمعرف قناتك (يجب أن يبدأ بـ @)
# ملاحظة: يجب أن يكون البوت مشرفاً في هذه القناة ليتمكن من التحقق من الأعضاء
FORCE_SUB_CHANNEL = '@mornvg'

# --------------------------------------------------------- #


# دالة الأمر /start
async def start(update: Update, context: CallbackContext) -> None:
    """إرسال رسالة ترحيبية عند إرسال المستخدم للأمر /start."""
    welcome_message = (
        "أهلاً بك في بوت تحميل الفيديوهات!\n\n"
        "أرسل لي أي رابط من تيك توك أو انستقرام وسأقوم بتحميل الفيديو لك بدون علامة مائية.\n\n"
        "Welcome to the Video Downloader Bot!\n\n"
        "Send me any link from TikTok or Instagram, and I'll download the video for you without a watermark."
    )
    await update.message.reply_text(welcome_message)

def download_video_from_url(url: str, chat_id: int) -> str:
    """تحميل الفيديو من الرابط باستخدام yt-dlp وحفظه مؤقتاً."""
    filename_template = f"downloads/{chat_id}-{int(time.time())}.%(ext)s"
    
    if not os.path.exists('downloads'):
        os.makedirs('downloads')

    ydl_opts = {
        'outtmpl': filename_template,
        'format': 'best[ext=mp4]/best',
        'noplaylist': True,
        'quiet': True,
        'merge_output_format': 'mp4',
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info_dict = ydl.extract_info(url, download=True)
            downloaded_file_path = ydl.prepare_filename(info_dict)
            return downloaded_file_path
    except Exception as e:
        logger.error(f"yt-dlp failed for URL {url} with error: {e}")
        raise

async def handle_message(update: Update, context: CallbackContext) -> None:
    """التعامل مع الرسائل النصية التي تحتوي على روابط."""
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    # --- بداية كود الاشتراك الإجباري ---
    # التحقق فقط إذا تم تعيين اسم القناة
    if FORCE_SUB_CHANNEL != '@YOUR_CHANNEL_USERNAME':
        try:
            member = await context.bot.get_chat_member(chat_id=FORCE_SUB_CHANNEL, user_id=user_id)
            # التحقق من أن المستخدم ليس خارج القناة أو محظوراً
            if member.status not in ['creator', 'administrator', 'member']:
                subscribe_message = (
                    f"عذراً، يجب عليك الاشتراك في القناة أولاً لاستخدام البوت.\n\n"
                    f"اشترك من هنا: {FORCE_SUB_CHANNEL}\n\n"
                    f"بعد الاشتراك، أرسل الرابط مرة أخرى."
                )
                await update.message.reply_text(subscribe_message)
                return # إيقاف التنفيذ إذا لم يكن مشتركاً
        except Exception as e:
            logger.error(f"Error checking subscription for user {user_id} in channel {FORCE_SUB_CHANNEL}: {e}")
            await update.message.reply_text("⚠️ حدث خطأ في التحقق من اشتراكك. يرجى التأكد من أن معرف القناة صحيح وأن البوت مشرف فيها.")
            return
    # --- نهاية كود الاشتراك الإجباري ---

    message_text = update.message.text
    url_pattern = r"(https?://(?:www\.)?(?:tiktok\.com|instagram\.com)/[^\s]+)"
    match = re.search(url_pattern, message_text)

    if not match:
        await update.message.reply_text("يرجى إرسال رابط صحيح من تيك توك أو انستقرام.")
        return

    url = match.group(0)
    
    processing_message = await update.message.reply_text("📥 جارِ التحميل، يرجى الانتظار قليلاً...")

    try:
        video_path = download_video_from_url(url, chat_id)

        with open(video_path, 'rb') as video_file:
            # تم حذف التوقيع (caption) بناءً على طلبك
            await context.bot.send_video(
                chat_id=chat_id,
                video=video_file,
            )
        
        os.remove(video_path)

    except Exception as e:
        logger.error(f"Failed to process URL {url}: {e}")
        await update.message.reply_text("⚠️ حدث خطأ أثناء محاولة تحميل الفيديو. يرجى التأكد من أن الرابط صحيح وأن الحساب عام.")
    finally:
        await context.bot.delete_message(chat_id=chat_id, message_id=processing_message.message_id)


def main() -> None:
    """تشغيل البوت."""