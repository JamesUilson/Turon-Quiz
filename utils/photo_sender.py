"""
Rasmli xabar yuborish yordamchi moduli.
file_id yoki URL bo'lsa — rasmli, bo'lmasa — rasmsiz yuboradi.
Aiogram bilan mos ishlaydi, URL xatolarini tutib qoladi.
"""
from aiogram import Bot
from aiogram.types import Message, InlineKeyboardMarkup


async def send_photo_or_text(
    target,           # Message yoki (bot, chat_id) tuple
    photo_key: str,
    text: str,
    reply_markup: InlineKeyboardMarkup = None,
    parse_mode: str = "HTML"
):
    """
    Agar PHOTOS[photo_key] bo'lsa rasmli yuboradi,
    bo'lmasa faqat matn yuboradi. Xato bo'lsa matn yuboradi.
    """
    from config import PHOTOS

    photo = PHOTOS.get(photo_key)

    if isinstance(target, Message):
        send_photo = target.answer_photo
        send_text  = target.answer
    else:
        bot, chat_id = target
        async def send_photo(photo, caption, **kw):
            return await bot.send_photo(chat_id, photo, caption=caption, **kw)
        async def send_text(text, **kw):
            return await bot.send_message(chat_id, text, **kw)

    if photo:
        try:
            return await send_photo(
                photo,
                caption=text,
                reply_markup=reply_markup,
                parse_mode=parse_mode
            )
        except Exception:
            pass  # URL ishlamasa matn bilan davom ет

    return await send_text(
        text,
        reply_markup=reply_markup,
        parse_mode=parse_mode
    )


async def edit_or_resend(call, photo_key: str, text: str,
                          reply_markup=None, parse_mode="HTML"):
    """
    Callback uchun: caption edit yoki matn edit.
    Xato bo'lsa yangi xabar yuboradi.
    """
    from config import PHOTOS
    photo = PHOTOS.get(photo_key)
    try:
        if photo and hasattr(call.message, 'caption'):
            await call.message.edit_caption(
                caption=text, reply_markup=reply_markup, parse_mode=parse_mode
            )
        else:
            await call.message.edit_text(
                text, reply_markup=reply_markup, parse_mode=parse_mode
            )
    except Exception:
        await send_photo_or_text(
            call.message, photo_key, text, reply_markup, parse_mode
        )