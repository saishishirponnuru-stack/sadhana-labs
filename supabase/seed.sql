INSERT INTO auth.users (
    id,
    instance_id,
    aud,
    role,
    email,
    encrypted_password,
    email_confirmed_at,
    raw_app_meta_data,
    raw_user_meta_data,
    created_at,
    updated_at,
    confirmation_token,
    email_change,
    email_change_token_new,
    recovery_token
)
VALUES (
    '00000000-0000-4000-8000-000000000001',
    '00000000-0000-0000-0000-000000000000',
    'authenticated',
    'authenticated',
    'demo@sadhana.local',
    '',
    now(),
    '{"provider":"email","providers":["email"]}'::jsonb,
    '{"demo":true,"label":"DEMO"}'::jsonb,
    now(),
    now(),
    '',
    '',
    '',
    ''
)
ON CONFLICT (id) DO NOTHING;

INSERT INTO public.profiles (user_id, display_name, timezone, onboarding_step)
VALUES (
    '00000000-0000-4000-8000-000000000001',
    'DEMO - local fixture',
    'Asia/Kolkata',
    'welcome'
)
ON CONFLICT (user_id) DO NOTHING;

INSERT INTO public.skills (slug, name, category, half_life_days)
VALUES
    ('dsa-arrays-hashing', 'Arrays and Hashing', 'dsa', 60),
    ('dsa-problem-solving', 'DSA Problem Solving', 'dsa', 60),
    ('dsa-two-pointers', 'Two Pointers', 'dsa', 60),
    ('dsa-trees', 'Trees', 'dsa', 60),
    ('dsa-graphs', 'Graphs', 'dsa', 60),
    ('dsa-dynamic-programming', 'Dynamic Programming', 'dsa', 60),
    ('language-python', 'Python', 'language', 60),
    ('language-typescript', 'TypeScript', 'language', 60),
    ('cs-operating-systems', 'Operating Systems', 'cs_fundamentals', 45),
    ('cs-databases', 'Database Systems', 'cs_fundamentals', 45),
    ('cs-networking', 'Computer Networking', 'cs_fundamentals', 45),
    ('ml-fundamentals', 'Machine Learning Fundamentals', 'ml', 45),
    ('web-api-design', 'API Design', 'web', 45),
    ('tools-git', 'Git', 'tools', 60),
    ('communication-explanation', 'Technical Explanation', 'communication', 90)
ON CONFLICT (slug) DO NOTHING;
