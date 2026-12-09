from __future__ import annotations

from typing import Any


STRINGS: dict[str, dict[str, str]] = {
    "en": {
        "welcome": (
            "<b>Welcome to YouTube Downloader</b>\n\n"
            "⚡ Fast downloads  |  ⭐ HD quality up to 1080p\n"
            "📦 Audio &amp; video  |  🚫 Ad-free with Premium"
        ),
        "menu_ready": "Choose an option below to get started.",
        "download": "📥 Download YouTube",
        "buy": "💎 Buy Premium",
        "howto": "📖 How to Use",
        "language": "🌐 Language (EN / ខ្មែរ)",
        "account": "👤 My Account",
        "upgrade": "💎 Upgrade to Premium",
        "howto_inline": "📖 How to Use",
        "language_inline": "🌐 ភាសាខ្មែរ / English",
        "howto_text": (
            "<b>How to use</b>\n"
            "1. Send a YouTube video, Shorts, or youtu.be link.\n"
            "2. Choose a format and quality.\n"
            "3. Free downloads require an ad or the daily skip; Premium is ad-free.\n\n"
            "Only download videos you have the right to save."
        ),
        "send_link": "Send a YouTube link to get started.",
        "invalid_link": "That does not look like a supported YouTube link. Please send a valid video URL.",
        "ad_gate": (
            "To continue your download, watch a short ad (5 sec) or upgrade to "
            "Premium for unlimited ad-free downloads."
        ),
        "watch_ad": "👉 Watch Ad (5s)",
        "skip": "⏭️ Skip (Limited Daily Quota)",
        "quota_used": "Your free skip was used in the last 24 hours. Watch the ad or buy Premium.",
        "ad_open": "Open the mini app and complete the 5-second ad timer to continue.",
        "ad_invalid": "This ad session is invalid or expired. Please try again.",
        "ad_missing": "Set ADSTERRA_DIRECT_LINK in .env to enable the ad viewer.",
        "formats": "Choose a download format:",
        "q1080": "🎬 1080p HD",
        "q720": "🎬 720p",
        "q360": "🎬 360p",
        "mp3": "🎵 MP3 Audio",
        "download_start": "Preparing your download…",
        "download_progress": "Downloading: {percent}%\n{bar}",
        "download_failed": "Could not download that video. It may be unavailable or exceed the Telegram upload limit.",
        "premium_only": "This feature is for Premium subscribers.",
        "account_info": "👤 Your account\nPremium: {status}\nExpires: {expiry}\nFree skip: {quota}",
        "active": "Active",
        "not_active": "Not active",
        "skip_available": "Available",
        "skip_wait": "Available again in {hours}h {minutes}m",
        "choose_plan": "Choose a Premium plan:",
        "plan_7": "⚡ 7 Days Pass — $0.99 (4,000 ៛)",
        "plan_30": "🔥 1 Month VIP — $2.49 (10,000 ៛) · Most Popular",
        "plan_90": "👑 3 Months Pro — $5.99 (24,000 ៛)",
        "plan_365": "💎 1 Year Unlimited — $14.99 (60,000 ៛)",
        "choose_gateway": "Choose a payment gateway:",
        "bakong": "🏦 Bakong KHQR",
        "aba": "💳 ABA KHQR",
        "payment_unavailable": "Payment setup is incomplete. Please contact the administrator.",
        "payment_failed": "Could not create the payment QR: {error}",
        "payment_created": "Scan this KHQR to pay for {plan}. The QR expires in 10 minutes.",
        "check_status": "🔄 Check Payment Status",
        "cancel": "❌ Cancel",
        "payment_pending": "Payment is still pending.",
        "payment_expired": "This payment QR expired. Start a new payment to try again.",
        "payment_failed_status": "Payment was not completed.",
        "payment_success": "✅ Payment confirmed for {plan} (${amount}).\nPremium is active until {expiry}.",
        "payment_unknown": "Payment was not found. Please contact support if you already paid.",
        "cancelled": "Payment cancelled.",
        "admin_stats": "📊 Ad stats",
        "stats_unavailable": "Adsterra stats are not configured.",
        "generic_error": "Something went wrong. Please try again.",
        "ad_completed": "Ad timer complete. Choose your format below.",
    },
    "km": {
        "welcome": (
            "<b>សូមស្វាគមន៍មកកាន់ YouTube Downloader</b>\n\n"
            "⚡ ទាញយកលឿន  |  ⭐ គុណភាព HD ដល់ 1080p\n"
            "📦 សំឡេង និងវីដេអូ  |  🚫 គ្មានការផ្សាយពាណិជ្ជកម្មជាមួយ Premium"
        ),
        "menu_ready": "ចុចប៊ូតុងខាងក្រោមដើម្បីចាប់ផ្តើម។",
        "download": "📥 ទាញយក YouTube",
        "buy": "💎 ទិញ Premium",
        "howto": "📖 របៀបប្រើ",
        "language": "🌐 ភាសា (EN / ខ្មែរ)",
        "account": "👤 គណនីរបស់ខ្ញុំ",
        "upgrade": "💎 ដំឡើងទៅ Premium",
        "howto_inline": "📖 របៀបប្រើ",
        "language_inline": "🌐 English / ភាសាខ្មែរ",
        "howto_text": (
            "<b>របៀបប្រើ</b>\n"
            "1. ផ្ញើតំណ YouTube វីដេអូ Shorts ឬ youtu.be។\n"
            "2. ជ្រើសទម្រង់ និងគុណភាព។\n"
            "3. ការទាញយកឥតគិតថ្លៃត្រូវមើលពាណិជ្ជកម្ម ឬប្រើការរំលងប្រចាំថ្ងៃ។\n\n"
            "សូមទាញយកតែវីដេអូដែលអ្នកមានសិទ្ធិរក្សាទុក។"
        ),
        "send_link": "ផ្ញើតំណ YouTube ដើម្បីចាប់ផ្តើម។",
        "invalid_link": "តំណនេះមិនមែនជាតំណ YouTube ដែលគាំទ្រទេ។ សូមផ្ញើ URL ត្រឹមត្រូវ។",
        "ad_gate": "ដើម្បីបន្ត សូមមើលពាណិជ្ជកម្មខ្លី (៥ វិនាទី) ឬដំឡើងទៅ Premium ដើម្បីទាញយកគ្មានកំណត់ និងគ្មានផ្សាយពាណិជ្ជកម្ម។",
        "watch_ad": "👉 មើលពាណិជ្ជកម្ម (៥ វិ.)",
        "skip": "⏭️ រំលង (កំណត់ប្រចាំថ្ងៃ)",
        "quota_used": "អ្នកបានប្រើការរំលងឥតគិតថ្លៃក្នុង ២៤ ម៉ោងចុងក្រោយហើយ។ សូមមើលពាណិជ្ជកម្ម ឬទិញ Premium។",
        "ad_open": "បើក Mini App ហើយបញ្ចប់ម៉ោងរាប់ថយក្រោយ ៥ វិនាទីដើម្បីបន្ត។",
        "ad_invalid": "សម័យផ្សាយពាណិជ្ជកម្មមិនត្រឹមត្រូវ ឬផុតកំណត់។ សូមព្យាយាមម្តងទៀត។",
        "ad_missing": "សូមកំណត់ ADSTERRA_DIRECT_LINK ក្នុង .env ដើម្បីបើកកម្មវិធីមើលពាណិជ្ជកម្ម។",
        "formats": "ជ្រើសទម្រង់ទាញយក៖",
        "q1080": "🎬 1080p HD",
        "q720": "🎬 720p",
        "q360": "🎬 360p",
        "mp3": "🎵 សំឡេង MP3",
        "download_start": "កំពុងរៀបចំការទាញយក…",
        "download_progress": "កំពុងទាញយក៖ {percent}%\n{bar}",
        "download_failed": "មិនអាចទាញយកវីដេអូនេះបានទេ។ វាអាចមិនមាន ឬធំពេកសម្រាប់ Telegram។",
        "premium_only": "មុខងារនេះសម្រាប់សមាជិក Premium ប៉ុណ្ណោះ។",
        "account_info": "👤 គណនីរបស់អ្នក\nPremium៖ {status}\nផុតកំណត់៖ {expiry}\nការរំលងឥតគិតថ្លៃ៖ {quota}",
        "active": "កំពុងប្រើ",
        "not_active": "មិនសកម្ម",
        "skip_available": "អាចប្រើបាន",
        "skip_wait": "អាចប្រើម្ដងទៀតក្នុង {hours} ម៉ោង {minutes} នាទី",
        "choose_plan": "ជ្រើសគម្រោង Premium៖",
        "plan_7": "⚡ ៧ ថ្ងៃ — $0.99 (4,000 ៛)",
        "plan_30": "🔥 ១ ខែ VIP — $2.49 (10,000 ៛) · ពេញនិយម",
        "plan_90": "👑 ៣ ខែ Pro — $5.99 (24,000 ៛)",
        "plan_365": "💎 ១ ឆ្នាំ — $14.99 (60,000 ៛)",
        "choose_gateway": "ជ្រើសរើសវិធីបង់ប្រាក់៖",
        "bakong": "🏦 Bakong KHQR",
        "aba": "💳 ABA KHQR",
        "payment_unavailable": "ការកំណត់ការទូទាត់មិនទាន់រួចរាល់ទេ។ សូមទាក់ទងអ្នកគ្រប់គ្រង។",
        "payment_failed": "មិនអាចបង្កើត QR ទូទាត់បានទេ៖ {error}",
        "payment_created": "ស្កេន KHQR នេះដើម្បីបង់ប្រាក់សម្រាប់ {plan}។ QR ផុតកំណត់ក្នុង ១០ នាទី។",
        "check_status": "🔄 ពិនិត្យស្ថានភាពបង់ប្រាក់",
        "cancel": "❌ បោះបង់",
        "payment_pending": "ការបង់ប្រាក់កំពុងរង់ចាំ។",
        "payment_expired": "QR នេះផុតកំណត់ហើយ។ ចាប់ផ្តើមការបង់ប្រាក់ថ្មី។",
        "payment_failed_status": "ការបង់ប្រាក់មិនបានសម្រេចទេ។",
        "payment_success": "✅ បង់ប្រាក់ជោគជ័យសម្រាប់ {plan} (${amount})!\nPremium សកម្មរហូតដល់ {expiry}។",
        "payment_unknown": "រកមិនឃើញការបង់ប្រាក់ទេ។ ប្រសិនបើអ្នកបានបង់រួច សូមទាក់ទងជំនួយ។",
        "cancelled": "បានបោះបង់ការបង់ប្រាក់។",
        "admin_stats": "📊 ស្ថិតិផ្សាយពាណិជ្ជកម្ម",
        "stats_unavailable": "មិនទាន់កំណត់ស្ថិតិ Adsterra ទេ។",
        "generic_error": "មានបញ្ហាកើតឡើង។ សូមព្យាយាមម្ដងទៀត។",
        "ad_completed": "បានបញ្ចប់ម៉ោងផ្សាយពាណិជ្ជកម្ម។ សូមជ្រើសទម្រង់ខាងក្រោម។",
    },
}


def tr(language: str, key: str, **values: Any) -> str:
    return STRINGS.get(language, STRINGS["en"]).get(key, STRINGS["en"].get(key, key)).format(**values)


def locale_key(language: str, key: str) -> str:
    return STRINGS.get(language, STRINGS["en"])[key]
