create table users (
	user_id SERIAL primary key,
	user_name VARCHAR(50) not null,
	email VARCHAR(120) not null
);

create table russian_words (
	word_id SERIAL PRIMARY key,
	user_id INT,
	word VARCHAR(100) not null,
	difinition TEXT,
	foreign key (user_id) references users(user_id)
);

create table  word_choices (
	choice_id SERIAL primary  key,
	russian_word_id INT,
	english_word VARCHAR(100) not null,
	is_correct BOOLEAN not null,
	foreign key (russian_word_id) references russian_words(word_id)
);