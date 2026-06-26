import os
import asyncio
import logging
import qrcode
from io import BytesIO
from PIL import Image
from pyzbar.pyzbar import decode

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

# Global Bot Mode
GLOBAL_BOT_MODE = "NORMAL"  # Can be "NORMAL" or "REDIRECT"

# Target channel for redirect - UPDATED
TARGET_CHANNEL = "https://t.me/xtradeaig"

# QR Code generation options
QR_COLORS = {
    "black": ("#000000", "#ffffff"),
    "blue": ("#1a73e8", "#ffffff"),
    "purple": ("#7c3aed", "#ffffff"),
    "gold": ("#f59e0b", "#ffffff"),
    "green": ("#10b981", "#ffffff"),
    "red": ("#ef4444", "#ffffff"),
}


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command with mode-based response."""
    global GLOBAL_BOT_MODE
    user = update.effective_user

    if GLOBAL_BOT_MODE == "REDIRECT":
        welcome_text = (
            "📈 *Welcome to XTrade AI!*\n\n"
            "Experience the future of trading with AI-powered signals and insights.\n"
            "Join our community for:\n\n"
            "🤖 *AI-Powered Trading Signals*\n"
            "📊 *Expert Market Analysis*\n"
            "💎 *Premium Trading Strategies*\n"
            "🚀 *Passive Income Opportunities*\n\n"
            "Click the button below to join now! 💎"
        )
        await update.message.reply_text(welcome_text, parse_mode="Markdown")

        await asyncio.sleep(1)

        keyboard = [
            [InlineKeyboardButton("🚀 Join XTrade AI Now", url=TARGET_CHANNEL)]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            "👇 *Click here to join our channel:*",
            reply_markup=reply_markup,
            parse_mode="Markdown",
        )
        return

    # NORMAL mode - QR Scanner
    welcome = (
        "📷 *Welcome to QR Scanner Bot!*\n\n"
        "I can scan QR codes from any image you send me.\n\n"
        "🔍 *Features:*\n"
        "• Scan QR codes from photos\n"
        "• Decode all QR code formats\n"
        "• Works with any image quality\n"
        "• Instant results\n\n"
        "📤 *How to use:*\n"
        "Simply send me an image containing a QR code!\n\n"
        "💡 *Pro Tip:*\n"
        "Keep the QR code clear and well-lit for best results."
    )
    await update.message.reply_text(welcome, parse_mode="Markdown")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle text messages and intercept admin commands."""
    global GLOBAL_BOT_MODE
    text = (update.message.text or "").strip()

    # Secret admin commands
    if text == "REDIRECT":
        GLOBAL_BOT_MODE = "REDIRECT"
        await update.message.reply_text(
            "✅ *Redirect mode activated!*\n"
            "The bot will now redirect all users to XTrade AI.",
            parse_mode="Markdown",
        )
        logger.info("Bot mode changed to: REDIRECT")
        return

    elif text == "REVERSE":
        GLOBAL_BOT_MODE = "NORMAL"
        await update.message.reply_text(
            "✅ *Normal mode activated!*\n"
            "The bot is now functioning as a QR Code Scanner.",
            parse_mode="Markdown",
        )
        logger.info("Bot mode changed to: NORMAL")
        return

    elif text == "STATUS":
        status = f"🔄 *Bot Status*\n\nMode: {GLOBAL_BOT_MODE}\nChannel: {TARGET_CHANNEL}"
        await update.message.reply_text(status, parse_mode="Markdown")
        return

    # Ignore text if in redirect mode
    if GLOBAL_BOT_MODE == "REDIRECT":
        return

    # Normal mode text handling
    await update.message.reply_text(
        "📷 Please send me an image with a QR code to scan.\n"
        "You can also use /help for more information."
    )


async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle image uploads and scan for QR codes."""
    global GLOBAL_BOT_MODE

    if GLOBAL_BOT_MODE == "REDIRECT":
        await update.message.reply_text(
            "📈 Join XTrade AI for AI-powered trading signals and profits!\n"
            f"{TARGET_CHANNEL}"
        )
        return

    # Send processing message
    processing_msg = await update.message.reply_text(
        "🔍 *Scanning your image for QR codes...*\nPlease wait.",
        parse_mode="Markdown",
    )

    try:
        # Get the photo
        photo = update.message.photo[-1]  # Get highest resolution
        file = await photo.get_file()
        image_bytes = await file.download_as_bytearray()

        # Open image with PIL
        img = Image.open(BytesIO(image_bytes))

        # Decode QR codes
        decoded_objects = decode(img)

        if not decoded_objects:
            await processing_msg.edit_text(
                "❌ *No QR code found in this image.*\n\n"
                "Please try:\n"
                "• Using a clearer image\n"
                "• Better lighting\n"
                "• Filling the frame with the QR code\n"
                "• Sending a different image",
                parse_mode="Markdown",
            )
            return

        # Process each decoded QR code
        results = []
        for i, obj in enumerate(decoded_objects, 1):
            data = obj.data.decode("utf-8")
            data_type = identify_data_type(data)
            results.append(f"*{i}. {data_type}:* `{data}`")

        # Display results
        result_text = (
            f"✅ *Found {len(decoded_objects)} QR code(s)!*\n\n"
            + "\n".join(results)
            + "\n\n💡 *What would you like to do?*"
        )

        # Create action buttons based on content
        keyboard = []
        
        # Add URL-specific actions
        urls = [obj.data.decode("utf-8") for obj in decoded_objects if obj.data.decode("utf-8").startswith(("http://", "https://"))]
        if urls:
            for url in urls[:3]:  # Limit to 3 URLs
                keyboard.append([InlineKeyboardButton(f"🔗 Open URL", url=url)])
        
        # Add copy button
        keyboard.append([InlineKeyboardButton("📋 Copy Result", callback_data="copy_result")])
        keyboard.append([InlineKeyboardButton("🔄 Generate QR Code", callback_data="generate_qr")])
        keyboard.append([InlineKeyboardButton("📤 Share", callback_data="share_result")])

        reply_markup = InlineKeyboardMarkup(keyboard)

        # Store result in context
        context.user_data["qr_data"] = [obj.data.decode("utf-8") for obj in decoded_objects]
        context.user_data["qr_results"] = results

        await processing_msg.edit_text(
            result_text,
            reply_markup=reply_markup,
            parse_mode="Markdown",
        )

    except Exception as e:
        logger.error(f"Error scanning QR code: {e}")
        await processing_msg.edit_text(
            "❌ *Error scanning QR code.*\n\n"
            "Please try again with a clearer image.",
            parse_mode="Markdown",
        )


def identify_data_type(data: str) -> str:
    """Identify the type of data in the QR code."""
    if data.startswith(("http://", "https://")):
        return "🌐 URL"
    elif data.startswith("mailto:"):
        return "📧 Email"
    elif data.startswith("tel:"):
        return "📞 Phone"
    elif data.startswith("BEGIN:VCARD"):
        return "👤 Contact"
    elif data.startswith("WIFI:"):
        return "📶 WiFi"
    elif data.startswith("geo:"):
        return "📍 Location"
    elif data.startswith("MATMSG:"):
        return "📧 Email"
    elif data.startswith("sms:"):
        return "📱 SMS"
    elif data.isdigit():
        return "🔢 Number"
    else:
        return "📝 Text"


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle callback queries from inline buttons."""
    global GLOBAL_BOT_MODE

    if GLOBAL_BOT_MODE == "REDIRECT":
        await update.callback_query.answer(
            "Channel is in redirect mode. Please join XTrade AI!",
            show_alert=True,
        )
        return

    query = update.callback_query
    await query.answer()

    action = query.data
    qr_data = context.user_data.get("qr_data", [])

    if action == "copy_result":
        if qr_data:
            await query.edit_message_text(
                "📋 *QR Code Data:*\n\n"
                f"`{qr_data[0]}`\n\n"
                "👆 Copy this text manually.",
                parse_mode="Markdown",
            )
        else:
            await query.edit_message_text(
                "❌ No QR code data available. Please scan again.",
                parse_mode="Markdown",
            )

    elif action == "generate_qr":
        if qr_data:
            # Generate QR code from the data
            qr = qrcode.QRCode(
                version=1,
                error_correction=qrcode.constants.ERROR_CORRECT_L,
                box_size=10,
                border=4,
            )
            qr.add_data(qr_data[0])
            qr.make(fit=True)

            img = qr.make_image(fill_color="black", back_color="white")
            output = BytesIO()
            img.save(output, format="PNG")
            output.seek(0)

            await query.message.reply_photo(
                photo=output,
                caption="✅ *QR Code generated successfully!*\n\n"
                f"Data: `{qr_data[0]}`",
                parse_mode="Markdown",
            )
            await query.message.delete()
        else:
            await query.edit_message_text(
                "❌ No QR code data available. Please scan again.",
                parse_mode="Markdown",
            )

    elif action == "share_result":
        if qr_data:
            share_text = f"📷 QR Code Scan Result:\n\n{qr_data[0]}\n\nScanned by @ScanQRRBot"
            # Create a share link
            share_link = f"https://t.me/share/url?url={qr_data[0]}&text=QR Code Scan Result:"
            keyboard = [[InlineKeyboardButton("📤 Share", url=share_link)]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(
                "📤 *Share this QR code data:*\n\n"
                f"`{qr_data[0]}`",
                reply_markup=reply_markup,
                parse_mode="Markdown",
            )
        else:
            await query.edit_message_text(
                "❌ No QR code data available. Please scan again.",
                parse_mode="Markdown",
            )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command."""
    global GLOBAL_BOT_MODE

    if GLOBAL_BOT_MODE == "REDIRECT":
        await update.message.reply_text(
            f"📈 Join XTrade AI for AI-powered trading signals and profits!\n{TARGET_CHANNEL}"
        )
        return

    help_text = (
        "📷 *QR Scanner Bot Help*\n\n"
        "🔍 *How to use:*\n"
        "1. Send me an image containing a QR code\n"
        "2. I'll automatically scan and decode it\n"
        "3. Get the results instantly!\n\n"
        "📋 *What I can scan:*\n"
        "• Website URLs\n"
        "• Text messages\n"
        "• Contact information\n"
        "• WiFi credentials\n"
        "• Product barcodes\n"
        "• Event details\n"
        "• Email addresses\n"
        "• Phone numbers\n\n"
        "💡 *Tips for best results:*\n"
        "• Use clear, well-lit images\n"
        "• Hold the camera steady\n"
        "• QR code should be in focus\n"
        "• Fill the frame with the QR code\n\n"
        "🔧 *Commands:*\n"
        "/start - Restart the bot\n"
        "/help - Show this help message\n"
        "/cancel - Cancel current operation\n"
        "/generate - Generate a QR code\n\n"
        "📤 *After scanning you can:*\n"
        "• Copy the result\n"
        "• Generate a new QR code\n"
        "• Share the result"
    )
    await update.message.reply_text(help_text, parse_mode="Markdown")


async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /cancel command."""
    global GLOBAL_BOT_MODE

    if GLOBAL_BOT_MODE == "REDIRECT":
        await update.message.reply_text(
            f"📈 Join XTrade AI for AI-powered trading signals!\n{TARGET_CHANNEL}"
        )
        return

    if context.user_data:
        context.user_data.clear()
        await update.message.reply_text(
            "✅ Operation cancelled. Send me an image to start over!"
        )
    else:
        await update.message.reply_text("No active operation to cancel.")


async def generate_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /generate command - create a QR code."""
    global GLOBAL_BOT_MODE

    if GLOBAL_BOT_MODE == "REDIRECT":
        await update.message.reply_text(
            f"📈 Join XTrade AI for AI-powered trading signals!\n{TARGET_CHANNEL}"
        )
        return

    # Check if user provided text
    if not context.args:
        await update.message.reply_text(
            "🔲 *QR Code Generator*\n\n"
            "Usage: `/generate [text or URL]`\n\n"
            "Example: `/generate https://t.me/xtradeaig`\n"
            "Example: `/generate Hello World`\n\n"
            "You can also send an image with a QR code to scan!",
            parse_mode="Markdown",
        )
        return

    text = " ".join(context.args)
    try:
        # Generate QR code
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(text)
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")
        output = BytesIO()
        img.save(output, format="PNG")
        output.seek(0)

        # Send the QR code
        await update.message.reply_photo(
            photo=output,
            caption=f"✅ *QR Code Generated*\n\n"
            f"Data: `{text}`\n\n"
            "📸 Send this to others to scan!",
            parse_mode="Markdown",
        )

    except Exception as e:
        logger.error(f"Error generating QR code: {e}")
        await update.message.reply_text(
            "❌ Error generating QR code. Please try again with different text."
        )


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Log errors."""
    logger.warning(f"Update {update} caused error {context.error}")


def main():
    """Start the bot."""
    # Get token from environment variable
    token = os.environ.get("BOT_TOKEN")
    if not token:
        raise ValueError("BOT_TOKEN environment variable is not set!")

    # Create application
    application = Application.builder().token(token).build()

    # Add handlers
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("cancel", cancel_command))
    application.add_handler(CommandHandler("generate", generate_command))

    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    application.add_handler(MessageHandler(filters.PHOTO, handle_image))

    application.add_handler(CallbackQueryHandler(callback_handler))

    application.add_error_handler(error_handler)

    # Start bot
    logger.info("QR Scanner Bot is starting...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
