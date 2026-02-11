import os
import telebot
import requests
from telebot import types
import logging
from flask import Flask, request, jsonify
import json

# ==================== FLASK APP and BOT initialization ====================
app = Flask(__name__)

# Logging setup
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# token (required for security purposes)  Environment Variable will put in)
token = os.environ.get('TELEGRAM_BOT_TOKEN','8511729136:AAFWnVK9Qv-J5bnNIVxATQOC_A7rzmcqzj8')
elos = telebot.TeleBot(token)

# Configuration
CHANNEL_URL = "https://t.me/+GaLEHJkMVodlODQ8"
GROUP_URL = "https://t.me/demon_10808"
TIMEOUT = 30  # Seconds (extended)

# ==================== New API configuration ====================
# API 1: WormGPT
WORMGPT_API_URL = "https://sii3.top/api/error/wormgpt.php"
WORMGPT_API_KEY = "DarkAI-WormGPT-E487DD2FDAAEDC31A56A8A84"

# API 2: Alternative DeepSeek
DEEPSEEK_ALT_API_URL = "https://sii3.top/api/deepseek/api.php"
DEEPSEEK_ALT_API_KEY = "DarkAI-DeepAI-8E19926A026AFE61A4AC41FC"
DEEPSEEK_ALT_MODEL = "deepseek-chat"  # Or another model according to your API

# Dictionary to store the user's selected model
# Key: user_id, Value: 'wormgpt' Come 'deepseek'
user_model_preference = {}

def create_main_markup():
    """Create the main button markup"""
    markup = types.InlineKeyboardMarkup(row_width=1)
    channel_btn = types.InlineKeyboardButton("𝗝𝗢𝗜𝗡 𝗢𝗙𝗙𝗜𝗖𝗜𝗔𝗟 𝗖𝗛𝗔𝗡𝗡𝗘𝗟 🔗", url=CHANNEL_URL)
    group_btn = types.InlineKeyboardButton("𝗨𝗦𝗘 𝗜𝗡 𝗚𝗥𝗢𝗨𝗣 👥", url=GROUP_URL)
    markup.add(channel_btn, group_btn)
    return markup

def create_channel_markup():
    """Channel button markup only"""
    markup = types.InlineKeyboardMarkup()
    channel_btn = types.InlineKeyboardButton("𝗝𝗢𝗜𝗡 𝗖𝗛𝗔𝗡𝗡𝗘𝗟 🔗", url=CHANNEL_URL)
    markup.add(channel_btn)
    return markup

def create_model_selection_markup():
    """Inline keyboard to select model"""
    markup = types.InlineKeyboardMarkup(row_width=1)
    wormgpt_btn = types.InlineKeyboardButton("🤖 WormGPT (Default)", callback_data="setmodel_wormgpt")
    deepseek_btn = types.InlineKeyboardButton("⚡ DeepSeek", callback_data="setmodel_deepseek")
    markup.add(wormgpt_btn, deepseek_btn)
    return markup

def send_to_wormgpt_api(question):
    """Calls the new WormGPT API"""
    try:
        response = requests.post(
            WORMGPT_API_URL,
            data={
                'key': WORMGPT_API_KEY,
                'text': question
            },
            timeout=TIMEOUT
        )
        
        if response.status_code == 200:
            data = response.json()
            if "response" in data:
                return data["response"]
            else:
                logger.error(f"WormGPT API response format error: {data}")
                return None
        else:
            logger.error(f"WormGPT API request failed with status {response.status_code}")
            return None
            
    except requests.exceptions.Timeout:
        logger.error("WormGPT API request timeout")
        return None
    except requests.exceptions.RequestException as e:
        logger.error(f"WormGPT API request error: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error in WormGPT API call: {e}")
        return None

def send_to_deepseek_alt_api(question):
    """Calls the optional DeepSeek API"""
    try:
        response = requests.post(
            DEEPSEEK_ALT_API_URL,
            data={
                'key': DEEPSEEK_ALT_API_KEY,
                'MODEL_HERE': DEEPSEEK_ALT_MODEL, # Parameter names according to the API
                'text': question  # Assumes parameter name is 'text'
            },
            timeout=TIMEOUT
        )
        
        if response.status_code == 200:
            data = response.json()
            # The response structure depends on the output of the API. Adjust.
            if "response" in data:
                return data["response"]
            elif "choices" in data and len(data["choices"]) > 0:
                return data["choices"][0].get("message", {}).get("content", "No content found.")
            else:
                # Try to find the answer
                logger.warning(f"DeepSeek Alt API unexpected format: {data}")
                # Return the text directly if it is a string
                if isinstance(data, str):
                    return data
                # Last resort: dump the entire response
                return json.dumps(data)[:2000] + "..."
        else:
            logger.error(f"DeepSeek Alt API request failed with status {response.status_code}")
            return None
            
    except requests.exceptions.Timeout:
        logger.error("DeepSeek Alt API request timeout")
        return None
    except requests.exceptions.RequestException as e:
        logger.error(f"DeepSeek Alt API request error: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error in DeepSeek Alt API call: {e}")
        return None

def get_user_model(user_id):
    """Returns the saved model preference for the user, default is WormGPT"""
    return user_model_preference.get(user_id, 'wormgpt')

def split_long_message(text, max_length=4000):
     """Breaks long messages into smaller pieces"""
    if len(text) <= max_length:
        return [text]
    
    parts = []
    current_part = ""
    paragraphs = text.split('\n\n')
    
    for paragraph in paragraphs:
        if len(current_part) + len(paragraph) + 2 <= max_length:
            if current_part:
                current_part += '\n\n' + paragraph
            else:
                current_part = paragraph
        else:
            if current_part:
                parts.append(current_part)
            current_part = paragraph
    
    if current_part:
        parts.append(current_part)
    
    final_parts = []
    for part in parts:
        if len(part) > max_length:
            for i in range(0, len(part), max_length):
                final_parts.append(part[i:i+max_length])
        else:
            final_parts.append(part)
    
    return final_parts

# ==================== New /model command ====================
@elos.message_handler(commands=['model'])
def model_selection(message):
    """Gives the user the option to choose the AI model"""
    try:
        current_model = get_user_model(message.from_user.id)
        model_text = "WormGPT" if current_model == 'wormgpt' else "DeepSeek"
        
        selection_text = f"""
🤖 **Select AI Model**

Current selection: **{model_text}**

Choose your favorite AI model from the button below:

• **WormGPT**: Default model, detailed answer.
• **DeepSeek**: Optional model, different style.

Your selection will be saved and used in the next `/bwt` command.
        """
        
        elos.send_message(message.chat.id, selection_text, 
                         parse_mode='Markdown',
                         reply_markup=create_model_selection_markup())
    
    except Exception as e:
        logger.error(f"Model selection error: {e}")
        elos.reply_to(message, "❌ Error loading modal menu.")

# ==================== Updated /start command ====================
@elos.message_handler(commands=['start'])
def start_message(message):
    try:
        # Set the new user to WormGPT by default
        if message.from_user.id not in user_model_preference:
            user_model_preference[message.from_user.id] = 'wormgpt'
            
        if message.chat.type in ['group', 'supergroup']:
            welcome_text = """
𝗪𝗘𝗟𝗖𝗢𝗠𝗘 𝗧𝗢 𝐁・𝐖・𝐓 𝗪𝗢𝗥𝗠 𝗚𝗣𝗧 𝗕𝗢𝗧! 🤖

⚡ 𝗡𝗢𝗪 𝗔𝗩𝗔𝗜𝗟𝗔𝗕𝗟𝗘 𝗜𝗡 𝗧𝗛𝗜𝗦 𝗚𝗥𝗢𝗨𝗣!

📌 𝗛𝗢𝗪 𝗧𝗢 𝗨𝗦𝗘:
`/bwt your question`

📝 𝗘𝗫𝗔𝗠𝗣𝗟𝗘:
`/bwt What is artificial intelligence?`

🔧 𝗡𝗘𝗪: Use `/model` to switch between AI models!

👉 𝗙𝗜𝗥𝗦𝗧 𝗝𝗢𝗜𝗡 𝗖𝗛𝗔𝗡𝗡𝗘𝗟, 𝗧𝗛𝗘𝗡 𝗔𝗦𝗞 𝗤𝗨𝗘𝗦𝗧𝗜𝗢𝗡𝗦!
            """
            
            elos.send_message(message.chat.id, welcome_text, 
                             parse_mode='Markdown', 
                             reply_markup=create_main_markup())
        
        elif message.chat.type == 'private':
            private_welcome = f"""
🤖 𝐁・𝐖・𝐓 𝗪𝗢𝗥𝗠 𝗚𝗣𝗧 𝗕𝗢𝗧 𝗔𝗖𝗧𝗜𝗩𝗔𝗧𝗘𝗗! ⚡

✨ 𝗙𝗘𝗔𝗧𝗨𝗥𝗘𝗦:
• 𝗗𝗨𝗔𝗟 𝗔𝗜 𝗠𝗢𝗗𝗘𝗟𝗦 (WormGPT & DeepSeek)
• 𝗚𝗥𝗢𝗨𝗣 & 𝗣𝗥𝗜𝗩𝗔𝗧𝗘 𝗦𝗨𝗣𝗣𝗢𝗥𝗧
• 𝗙𝗔𝗦𝗧 & 𝗔𝗖𝗖𝗨𝗥𝗔𝗧𝗘

📌 𝗜𝗡 𝗚𝗥𝗢𝗨𝗣𝗦: Use `/bwt your_question`
📌 𝗛𝗘𝗥𝗘: Just type your question
🔄 𝗦𝗪𝗜𝗧𝗖𝗛 𝗠𝗢𝗗𝗘𝗟: Use `/model`

⚠️ 𝗣𝗟𝗘𝗔𝗦𝗘 𝗙𝗜𝗥𝗦𝗧 𝗝𝗢𝗜𝗡 𝗢𝗨𝗥 𝗖𝗛𝗔𝗡𝗡𝗘𝗟!
            """
            
            elos.send_message(message.chat.id, private_welcome,
                             parse_mode='Markdown',
                             reply_markup=create_main_markup())
    
    except Exception as e:
        logger.error(f"Start error: {e}")
        try:
            elos.reply_to(message, "❌ Error in processing. Please try again.")
        except:
            pass

# ==================== Updated /bwt command ====================
@elos.message_handler(commands=['bwt'])
def handle_bwt(message):
    try:
        user_id = message.from_user.id
        selected_model = get_user_model(user_id)
        
        # Check if the question is given or not
        if len(message.text.split()) < 2:
            markup = types.InlineKeyboardMarkup()
            channel_btn = types.InlineKeyboardButton("𝗝𝗢𝗜𝗡 𝗖𝗛𝗔𝗡𝗡𝗘𝗟 🔗", url=CHANNEL_URL)
            example_btn = types.InlineKeyboardButton("𝗦𝗘𝗘 𝗘𝗫𝗔𝗠𝗣𝗟𝗘 📝", callback_data="show_example")
            model_btn = types.InlineKeyboardButton("𝗦𝗪𝗜𝗧𝗖𝗛 𝗠𝗢𝗗𝗘𝗟 🔧", callback_data="switch_model")
            markup.add(channel_btn)
            markup.add(example_btn, model_btn)
            
            model_name = "WormGPT" if selected_model == 'wormgpt' else "DeepSeek"
            reply_msg = f"""
❌ 𝗣𝗟𝗘𝗔𝗦𝗘 𝗔𝗦𝗞 𝗔 𝗤𝗨𝗘𝗦𝗧𝗜𝗢𝗡 𝗔𝗙𝗧𝗘𝗀 /bwt

📌 𝗙𝗢𝗥𝗠𝗔𝗧: `/bwt your question here`
📝 𝗘𝗫𝗔𝗠𝗣𝗟𝗘: `/bwt What is AI?`
🤖 𝗖𝗨𝗥𝗥𝗘𝗡𝗧 𝗠𝗢𝗗𝗘𝗟: {model_name}

⚠️ 𝗣𝗟𝗘𝗔𝗦𝗘 𝗝𝗢𝗜𝗡 𝗖𝗛𝗔𝗡𝗡𝗘𝗟 𝗙𝗜𝗥𝗦𝗧!
            """
            
            elos.reply_to(message, reply_msg, parse_mode='Markdown', reply_markup=markup)
            return
        
        # Remove question
        question = message.text.replace('/bwt', '', 1).strip()
        
        if not question:
            elos.reply_to(message, 
                         "⚠️ 𝗣𝗟𝗘𝗔𝗦𝗘 𝗧𝗬𝗣𝗘 𝗬𝗢𝗨𝗡𝗚 𝗤𝗨𝗘𝗦𝗧𝗜𝗢𝗡 𝗔𝗙𝗧𝗘𝗥 /bwt 𝗖𝗢𝗠𝗠𝗔𝗡𝗗\n\n"
                         "𝗙𝗶𝗿𝘀𝘁 𝗷𝗼𝗶𝗻 𝗰𝗵𝗮𝗻𝗻𝗲𝗹: @aiabowj",
                         parse_mode='Markdown',
                         reply_markup=create_channel_markup())
            return
        
        # Send typing indicator
        elos.send_chat_action(message.chat.id, "typing")
        
        # Call the API based on the selected model
        if selected_model == 'wormgpt':
            ai_response = send_to_wormgpt_api(question)
            model_display_name = "WORM GPT"
        else:  # deepseek
            ai_response = send_to_deepseek_alt_api(question)
            model_display_name = "DEEPSEEK"
        
        if ai_response:
            # Send a reply (split for longer responses)
            response_parts = split_long_message(ai_response)
            
            # Part 1 (with questions)
            first_part = f"""
🔍 𝗤𝗨𝗘𝗦𝗧𝗜𝗢𝗡: {question}

🤖 𝐁・𝐖・𝐓 {model_display_name}:

{response_parts[0]}
"""
            
            if len(response_parts) == 1:
                first_part += f"""
---
⚡ 𝗠𝗢𝗗𝗘𝗟: {model_display_name} | [𝗝𝗢𝗜𝗡 𝗖𝗛𝗔𝗡𝗡𝗘𝗟]({CHANNEL_URL})
                """
            
            # Send the first message
            sent_message = elos.reply_to(message, first_part, parse_mode='Markdown')
            
            Send the remaining parts
            for i, part in enumerate(response_parts[1:], 1):
                if i == len(response_parts) - 1:
                    part += f"""
---
⚡ 𝗠𝗢𝗗𝗲𝗟: {model_display_name} | [𝗝𝗢𝗜𝗡 𝗖𝗛𝗔𝗡𝗡𝗘𝗟]({CHANNEL_URL})
                    """
                elos.send_message(message.chat.id, part, parse_mode='Markdown')
            
        else:
            markup = types.InlineKeyboardMarkup()
            channel_btn = types.InlineKeyboardButton("𝗝𝗢𝗜𝗡 𝗖𝗛𝗔𝗡𝗡𝗘𝗟 🔗", url=CHANNEL_URL)
            retry_btn = types.InlineKeyboardButton("𝗥𝗘𝗧𝗥𝗬 🔄", callback_data="retry_question")
            model_btn = types.InlineKeyboardButton("𝗦𝗪𝗜𝗧𝗖𝗛 𝗠𝗢𝗗𝗘𝗟 🔧", callback_data="switch_model")
            markup.add(channel_btn, retry_btn, model_btn)
            
            elos.reply_to(message, 
                         f"⚠️ {model_display_name} 𝗦𝗘𝗥𝗩𝗜𝗖𝗘 𝗜𝗦 𝗖𝗨𝗥𝗥𝗘𝗡𝗧𝗟𝗬 𝗕𝗨𝗦𝗬.\n"
                         "𝗣𝗟𝗘𝗔𝗦𝗘 𝗧𝗥𝗬 𝗔𝗚𝗔𝗜𝗡 𝗜𝗡 𝗔 𝗠𝗢𝗠𝗨𝗡𝗧.",
                         parse_mode='Markdown',
                         reply_markup=markup)
    
    except requests.exceptions.Timeout:
        elos.reply_to(message, 
                     "⏰ 𝗥𝗘𝗤𝗨𝗘𝗦𝗧 𝗧𝗜𝗠𝗘𝗢𝗨𝗧. 𝗣𝗟𝗘𝗔𝗦𝗘 𝗧𝗥𝗬 𝗔𝗚𝗔𝗜𝗇.\n\n"
                     "𝗝𝗼𝗶𝗻 𝗰𝗵𝗮𝗻𝗻𝗲𝗹 𝗳𝗼𝗿 𝘂𝗽𝗱𝗮𝘁𝗲𝘀: @aiabowj",
                     parse_mode='Markdown',
                     reply_markup=create_channel_markup())
    except Exception as e:
        logger.error(f"bwt error: {e}")
        elos.reply_to(message, 
                     "❌ 𝗘𝗥𝗥𝗢𝗥 𝗣𝗥𝗢𝗖𝗘𝗦𝗦𝗜𝗡𝗚 𝗬𝗢𝗨𝗥 𝗥𝗘𝗤𝗨𝗘𝗦𝗧.\n\n"
                     "𝗣𝗹𝗲𝗮𝘀𝗲 𝗷𝗼𝗶𝗻 𝗰𝗵𝗮𝗻𝗻𝗲𝗹: @aiabowj",
                     parse_mode='Markdown',
                     reply_markup=create_channel_markup())

# ==================== Updated callback handler ====================
@elos.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    try:
        if call.data == "show_example":
            example_text = """
📝 𝗖𝗢𝗥𝗥𝗘𝗖𝗧 𝗘𝗫𝗔𝗠𝗣𝗟𝗘𝗦:

1️⃣ `/bwt What is artificial intelligence?`
2️⃣ `/bwt Explain quantum computing`
3️⃣ `/bwt How to learn Python?`
4️⃣ `/bwt What are black holes?`

❌ 𝗪𝗥𝗢𝗡𝗚 𝗘𝗫𝗔𝗠𝗣𝗟𝗘𝗦:
• `/bwt` (without question)
• Just `bwt` (without slash)

🔄 𝗦𝗪𝗜𝗧𝗖𝗛 𝗠𝗢𝗗𝗘𝗟: Use `/model` command!

⚠️ 𝗥𝗘𝗠𝗘𝗠𝗕𝗘𝗥: 𝗙𝗜𝗥𝗦𝗧 𝗝𝗢𝗜𝗡 𝗖𝗛𝗔𝗡𝗡𝗘𝗟!
            """
            
            elos.answer_callback_query(call.id, "Example shown!")
            elos.send_message(call.message.chat.id, example_text, 
                             parse_mode='Markdown', 
                             reply_markup=create_channel_markup())
        
        elif call.data == "use_in_group":
            group_instructions = """
📢 𝗧𝗢 𝗨𝗦𝗘 𝗜𝗡 𝗚𝗥𝗢𝗨𝗣:

1️⃣ 𝗔𝗗𝗗 𝗕𝗢𝗧 𝗧𝗢 𝗬𝗢𝗨𝗥 𝗚𝗥𝗢𝗨𝗣
2️⃣ 𝗦𝗘𝗡𝗗 `/start` 𝗜𝗡 𝗚𝗥𝗢𝗨𝗣
3️⃣ 𝗨𝗦𝗘 `/bwt your_question`

📌 𝗘𝗫𝗔𝗠𝗣𝗟𝗘:
`/bwt What is machine learning?`

⚡ 𝗕𝗢𝗧 𝗪𝗜𝗟𝗟 𝗥𝗘𝗣𝗟𝗬 𝗜𝗡 𝗚𝗥𝗢𝗨𝗣!

🔄 𝗦𝗪𝗜𝗧𝗖𝗛 𝗠𝗢𝗗𝗘𝗟: Use `/model`

⚠️ 𝗙𝗜𝗥𝗦𝗧 𝗝𝗢𝗜𝗡 𝗖𝗛𝗔𝗡𝗡𝗘𝗟: @aiabowj
            """
            
            elos.answer_callback_query(call.id, "Group instructions sent!")
            elos.send_message(call.message.chat.id, group_instructions, 
                             parse_mode='Markdown', 
                             reply_markup=create_channel_markup())
        
        elif call.data == "retry_question":
            elos.answer_callback_query(call.id, "Please send your question again with /bwt")
        
        elif call.data == "switch_model":
            current_model = get_user_model(call.from_user.id)
            model_text = "WormGPT" if current_model == 'wormgpt' else "DeepSeek"
            elos.answer_callback_query(call.id, f"Current model: {model_text}. Use /model to switch.")
        
        # New callback: modelSelection
        elif call.data.startswith("setmodel_"):
            user_id = call.from_user.id
            selected = call.data.replace("setmodel_", "")
            
            user_model_preference[user_id] = selected
            model_name = "WormGPT" if selected == 'wormgpt' else "DeepSeek"
            
            elos.answer_callback_query(call.id, f"✅ Model set to {model_name}!")
            
            # Send confirmation message
            confirm_text = f"""
✅ **AI Model Updated!**

Your preferred AI model has been set to **{model_name}**.

Your next question using `/bwt` will be processed by {model_name}.

💡 Tip: You can always change the model with the `/model` command.
            """
            elos.send_message(call.message.chat.id, confirm_text, parse_mode='Markdown')
    
    except Exception as e:
        logger.error(f"Callback error: {e}")

# ==================== Rest of the code (remains the same) ====================
# ... (Private Chat Handler `handle_private_question` और फ्लास्क वेबहुक रूट्स अपरिवर्तित रहेंगे)
# ... (Flask routes और main execution code also unchanged)

# ==================== Main Program ====================
if __name__ == "__main__":
    print("""
🤖 𝐁・𝐖・𝐓 𝗗𝗨𝗔𝗟 𝗔𝗜 𝗕𝗢𝗧 𝗦𝗧𝗔𝗥𝗧𝗜𝗡𝗚...
📢 𝗖𝗛𝗔𝗡𝗡𝗘𝗟: @aiabowj
⚡ 𝗠𝗢𝗗𝗘𝗟𝗦: WormGPT & DeepSeek
    """)
    
    # Webhook mode on render
    if os.environ.get('RENDER'):
        print("🚀 Environment: RENDER (Production - Webhook Mode)")
        set_webhook_on_render()
    else:
        # Polling mode on local
        print("🔧 Environment: LOCAL (Testing - Polling Mode)")
        elos.remove_webhook()
        try:
            elos.polling(none_stop=True, interval=1, timeout=30)
        except Exception as e:
            logger.error(f"Bot polling error: {e}")
            
            
            
            
            #pip install pyTelegramBotAPI==4.15.0 requests==2.31.0 Flask==3.0.0 gunicorn==21.2.0
