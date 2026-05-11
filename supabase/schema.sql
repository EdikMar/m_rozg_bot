-- Выполните в Supabase → SQL Editor

CREATE TABLE IF NOT EXISTS users (
    id BIGINT PRIMARY KEY,
    username TEXT,
    first_name TEXT,
    registered_at TIMESTAMP DEFAULT NOW(),
    is_active BOOLEAN DEFAULT true
);

CREATE TABLE IF NOT EXISTS channels (
    id SERIAL PRIMARY KEY,
    channel_username TEXT UNIQUE NOT NULL,
    channel_title TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS giveaways (
    id SERIAL PRIMARY KEY,
    title TEXT,
    prize_pool INTEGER,
    places JSONB DEFAULT '[]',
    start_date TIMESTAMP,
    end_date TIMESTAMP,
    is_active BOOLEAN DEFAULT false,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS participants (
    id SERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id),
    giveaway_id INTEGER REFERENCES giveaways(id),
    subscribed_channels JSONB DEFAULT '[]',
    registered_at TIMESTAMP DEFAULT NOW(),
    is_valid BOOLEAN DEFAULT true
);
