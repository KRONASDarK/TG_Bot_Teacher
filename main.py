import random
import psycopg2 as sql

from telebot import types, TeleBot, custom_filters
from telebot.storage import StateMemoryStorage
from telebot.handler_backends import State, StatesGroup

# Параметры подключения к БД
DB_PARAMS = {
    'database': 'EngBotDB',
    'user': 'postgres',
    'password': '7679'
}

print('Start telegram bot...')

state_storage = StateMemoryStorage()
token_bot = '8410672410:AAH43fgUCimjA6L9UDBSbNXZ6SMAx-QCWrA'
bot = TeleBot(token_bot, state_storage=state_storage)

known_users = []
userStep = {}
global_buttons = []  # Глобальная переменная для хранения кнопок
local_words = []


# Подключение к БД
def db_connection():
    try:
        # Подключаемся к базе данных
        connection = sql.connect(**DB_PARAMS)
    except Exception as e:
        return f'Ошибка подключения к базе данных: {e}'
    else:
        # Курсор для выполнения запросов
        cursor = connection.cursor()
        return connection, cursor


conn, cur = db_connection()

# Получение случайного русского слова и перевода из базы данных
def get_random_word():
    cur.execute('SELECT word_id, word FROM russian_words ORDER BY RANDOM() LIMIT 1')
    row = cur.fetchone()
    if row:
        id = int(row[0])
        cur.execute(
            '''SELECT choice_id, russian_word_id, english_word, is_correct 
                FROM word_choices 
                WHERE russian_word_id = %s''', (id,)
        )
        rows = cur.fetchall()
        translations = [{'choice_id': row[0], 'english_word': row[2], 'is_correct': bool(row[3])} for row in rows]
        return {'id': row[0], 'word': row[1], 'translations': translations}
    return None

# Функция формирования слов для не правильных вариантов
def list_not_correct_words():
    cur.execute('SELECT en_word FROM words')
    result_db = cur.fetchall()
    return result_db

incorrect_local_words = list_not_correct_words()

# Выбор четырёх вариантов ответов (один верный и три неверных)
def select_four_translations(translations):
    if len(local_words) > 0:
        random_word_l = random.randint(0, len(local_words) - 1)
        correct_translation = local_words[random_word_l][1][1]
        words = random.sample(incorrect_local_words, 3)
        words_list = []
        for words in words:
            words_list += words
        print(words_list)
        incorrect_translations = [word for word in words_list]
        result = [correct_translation] + [item for item in incorrect_translations]
        random.shuffle(result)
        return result

    else:
        correct_translation = next((transl for transl in translations if transl['is_correct']), None)
        incorrect_translations = [transl for transl in translations if not transl['is_correct']]

        if correct_translation and len(incorrect_translations) >= 3:
            selected_incorrect = random.sample(incorrect_translations, 3)
            result = [correct_translation['english_word']] + [item['english_word'] for item in selected_incorrect]
            random.shuffle(result)
            return result
    return None


def show_hint(*lines):
    return '\n'.join(lines)


def show_target(data):
    return f"{data['target_word']} -> {data['correct_answer']}"


class Command:
    ADD_WORD = 'Добавить слово ➕'
    DELETE_WORD = 'Удалить слово🔙'
    NEXT = 'Дальше ⏭️'


class MyStates(StatesGroup):
    target_word = State()
    translate_word = State()
    another_words = State()


def get_user_step(uid):
    if uid in userStep:
        return userStep[uid]
    else:
        known_users.append(uid)
        userStep[uid] = 0
        print("New user detected, who hasn't used '/start' yet")
        return 0


# Главная функция вывода карточки
@bot.message_handler(commands=['cards', 'start'])
def create_cards(message):
    cid = message.chat.id
    if cid not in known_users:
        known_users.append(cid)
        userStep[cid] = 0
        bot.send_message(cid, "Привет! Давай поизучаем английский...")

    # Получаем случайное русское слово и переводы
    random_word = get_random_word()
    if random_word:
        target_word = random_word['word']
        if len(local_words) == 0:
            translate = random_word['word']  # Исходное русское слово
        else:
            random_id = random.randint(0, len(local_words) - 1)
            translate = local_words[random_id][1][0]

        translations = random_word['translations']

        # Генерируем четыре варианта ответа (одну правильную и три неправильных)
        answer_options = select_four_translations(translations)
        if answer_options:
            correct_answer = next((transl['english_word'] for transl in translations if transl['is_correct']), '')

            # Формируем кнопки
            buttons = [types.KeyboardButton(option) for option in answer_options]
            random.shuffle(buttons)  # Перемешиваем кнопки

            # Добавляем служебные кнопки
            next_btn = types.KeyboardButton(Command.NEXT)
            add_word_btn = types.KeyboardButton(Command.ADD_WORD)
            delete_word_btn = types.KeyboardButton(Command.DELETE_WORD)
            buttons.extend([next_btn, add_word_btn, delete_word_btn])

            # Создаем разметку клавиатуры
            markup = types.ReplyKeyboardMarkup(row_width=2)
            markup.add(*buttons)

            # Запоминаем кнопки глобально
            global global_buttons
            global_buttons = buttons[:]

            greeting = "Выбери перевод слова: " + translate
            bot.send_message(message.chat.id, greeting, reply_markup=markup)
            bot.set_state(message.from_user.id, MyStates.target_word, message.chat.id)
            with bot.retrieve_data(message.from_user.id, message.chat.id) as data:
                data['target_word'] = target_word
                data['translate_word'] = translate
                data['correct_answer'] = correct_answer
        else:
            bot.send_message(message.chat.id, "Не удалось сформировать варианты ответа. Попробуй позже.")
    else:
        bot.send_message(message.chat.id, "Нет доступных слов для тренировки. Добавьте слова вручную.")


@bot.message_handler(func=lambda message: message.text == Command.NEXT)
def next_cards(message):
    create_cards(message)


@bot.message_handler(func=lambda message: message.text == Command.DELETE_WORD)
def delete_word(message):
    chat_id = message.chat.id
    bot.send_message(chat_id, "Введите слово, которое хотите удалить:", parse_mode='HTML')
    bot.register_next_step_handler(message, confirm_delete_word)

def confirm_delete_word(message):
    chat_id = message.chat.id
    deleted_word = message.text.strip()

    # Поиск слова среди существующих записей
    found = False
    for idx, entry in enumerate(local_words):
        if entry[0] == chat_id and entry[1][0] == deleted_word:
            del local_words[idx]
            found = True
            break

    if found:
        bot.send_message(chat_id, f"Слово '{deleted_word}' успешно удалено.", parse_mode='HTML')
    else:
        bot.send_message(chat_id, f"Слово '{deleted_word}' не найдено.", parse_mode='HTML')


@bot.message_handler(func=lambda message: message.text == Command.ADD_WORD)
def add_word(message):
    cid = message.chat.id
    userStep[cid] = 1
    bot.send_message(cid, "Введите новое русское слово:")
    bot.register_next_step_handler(message, process_add_word)


def process_add_word(message):
    new_word = message.text.strip().lower()
    bot.send_message(message.chat.id, f"Введите перевод слова '{new_word}':")
    bot.register_next_step_handler(message, lambda m: save_new_word(m, new_word))


def save_new_word(message, new_word):
    translation = message.text.strip().lower()
    # Сохраняем новое слово
    local_words.append([message.chat.id, [new_word, translation]])
    print(local_words)
    bot.send_message(message.chat.id, f"Слово '{new_word}' успешно добавлено!")


# Обработчик сообщений
@bot.message_handler(func=lambda m: True)
def message_reply(message):
    text = message.text.lower()
    chat_id = message.chat.id
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)

    with bot.retrieve_data(message.from_user.id, message.chat.id) as data:
        target_word = data.get('target_word', '')
        correct_answer = data.get('correct_answer', '')
        translate_word = data.get('translate_word', '')

        if text == correct_answer:
            # Правильный ответ: показываем управляющие кнопки
            next_btn = types.KeyboardButton(Command.NEXT)
            add_word_btn = types.KeyboardButton(Command.ADD_WORD)
            delete_word_btn = types.KeyboardButton(Command.DELETE_WORD)
            buttons = [next_btn, add_word_btn, delete_word_btn]
            markup.add(*buttons)
            hint = show_target(data)
            hint_text = ["Отлично! ❤️", hint]
        elif any(btn.text == text for btn in global_buttons):
            # Неправильный ответ: формируем подсказку
            hint = show_hint("Это неправильно 😟", f"Правильно: {correct_answer}", f"Продолжайте изучать слово: {translate_word}")
            # Здесь создадим новую разметку с теми же вариантами
            buttons = [types.KeyboardButton(btn.text) for btn in global_buttons]
            markup.add(*buttons)
        else:
            # Пользователь ввёл произвольный текст
            hint = "Ваш ответ не распознан."
            # Ничего не делаем с кнопками, оставляем их прежними
            pass

    bot.send_message(chat_id, hint, reply_markup=markup)

# Финишная настройка
bot.add_custom_filter(custom_filters.StateFilter(bot))
bot.infinity_polling(skip_pending=True)