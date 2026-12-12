ARTICLES = [
    {
        'slug': 'track-daily-milk-usage-without-billing-mistakes',
        'icon': 'bi-journal-check',
        'badge': 'Daily Tracking',
        'read_time': '4 min read',
        'published': 'December 2026',
        'title': 'How to Track Daily Milk Usage & Stop Monthly Billing Mistakes',
        'summary': 'Learn a simple 2-second daily routine to record morning and evening milk liters, handle extra deliveries, and verify your dairy bill at month end.',
        'sections': [
            {
                'heading': 'Why Paper Calendars and Kitchen Wall Tallies Fail',
                'paragraphs': [
                    'Most households rely on ticking a wall calendar or writing numbers on a kitchen notepad. Mid-month rate changes, occasional extra packets for guests, or skipped mornings when traveling are easy to forget.',
                    'At the end of the month, reconciling 30 days of half-liter adjustments by hand often leads to guesswork and awkward disputes with your milk vendor.',
                ],
            },
            {
                'heading': 'The Morning & Evening Session Method',
                'paragraphs': [
                    'Splitting entries into Morning, Evening, and Full Day sessions keeps your ledger crystal clear. If your regular morning delivery is 1.50 liters of Cow milk and you buy an extra 0.50 liter in the evening, logging both sessions separately prevents double-counting or overwritten notes.',
                    'Using a fixed default rate and quantity in Preferences lets you record a normal day with a single tap, while still allowing custom quantities whenever guests visit.',
                ],
            },
            {
                'heading': 'Reconciling Paid vs. Unpaid Balances',
                'paragraphs': [
                    'When you pay weekly or make a partial advance to your dairy vendor, marking individual entries as Paid keeps an exact running Balance Due. Before settling the month, export your ledger to PDF or send the formatted daily breakdown on WhatsApp so both you and your vendor agree on every liter.',
                ],
            },
        ],
    },
    {
        'slug': 'household-milk-budgeting-cow-buffalo-packet',
        'icon': 'bi-piggy-bank',
        'badge': 'Household Budgeting',
        'read_time': '5 min read',
        'published': 'December 2026',
        'title': 'Smart Household Milk Budgeting: Comparing Cow, Buffalo & Packet Milk',
        'summary': 'Understand how per-liter rates, daily average consumption, and monthly budget alerts help families control one of the steadiest recurring grocery expenses.',
        'sections': [
            {
                'heading': 'Why Milk Is a Core Monthly Budget Item',
                'paragraphs': [
                    'Unlike one-time shopping trips, milk is purchased almost every single day of the year. Even a small shift of 0.25 liters per day or ₹4 per liter changes your annual household food spend by thousands of rupees.',
                    'Tracking daily consumption alongside cost per liter shows both how much milk your family uses and your true daily average spend.',
                ],
            },
            {
                'heading': 'Comparing Milk Types in One Ledger',
                'paragraphs': [
                    'Many families buy Buffalo milk for curd and paneer while preferring Cow or Toned milk for daily tea and children. Tagging each entry by milk type (Cow, Buffalo, Full Cream, Toned, or Mixed) helps you see which variety drives your monthly bill.',
                ],
            },
            {
                'heading': 'Setting a Realistic Monthly Budget Alert',
                'paragraphs': [
                    'Set your target Monthly Budget in Milk Hisab Preferences. The dashboard progress bar turns green while you are comfortably within budget, amber above 80%, and red if extra festive purchases push you over target — giving you early visibility rather than a surprise bill on the 1st of the month.',
                ],
            },
        ],
    },
    {
        'slug': 'digital-milk-hisab-offline-sync-explained',
        'icon': 'bi-wifi-off',
        'badge': 'Offline & PWA',
        'read_time': '4 min read',
        'published': 'December 2026',
        'title': 'Why Digital Milk Hisab Beats Paper Diaries (Even Without Internet)',
        'summary': 'Discover how offline-first storage and automatic synchronization let you log milk deliveries in basements, kitchens, or rural areas with weak signal.',
        'sections': [
            {
                'heading': 'Built for Real-World Kitchens & Morning Deliveries',
                'paragraphs': [
                    'You often receive milk early in the morning when Wi-Fi is off or mobile data signal is weak. Traditional cloud-only websites refuse to load or lose your form input when the network drops.',
                    'Milk Hisab is an installable Progressive Web App (PWA) backed by local IndexedDB storage. Once opened, it saves new entries, edits, and deletions locally right on your device.',
                ],
            },
            {
                'heading': 'How Automatic Sync Protects Your Data',
                'paragraphs': [
                    'Every offline action is assigned a unique client UUID and timestamp. As soon as your phone or laptop reconnects to the internet, Milk Hisab automatically sends queued changes to PostgreSQL and reconciles timestamps across devices without creating duplicate records.',
                ],
            },
        ],
    },
    {
        'slug': 'share-monthly-milk-bill-whatsapp-excel-pdf',
        'icon': 'bi-file-earmark-spreadsheet',
        'badge': 'Reports & Sharing',
        'read_time': '3 min read',
        'published': 'December 2026',
        'title': 'How to Share Clean Monthly Milk Bills on WhatsApp, Excel & PDF',
        'summary': 'Step-by-step tips for sending transparent daily breakdowns to your dairy vendor and archiving yearly household expense statements.',
        'sections': [
            {
                'heading': 'One-Tap WhatsApp Summary for Dairy Vendors',
                'paragraphs': [
                    'Save your dairy vendor’s WhatsApp number in Preferences once. At month end, click Send WhatsApp Hisab to preview an itemized message showing total days, total liters, paid amount, balance due, and every date’s quantity and rate.',
                ],
            },
            {
                'heading': 'Archiving with Excel (.xlsx) and A4 PDF',
                'paragraphs': [
                    'Need to analyze annual dairy expenses or keep printable household records? Download an Excel workbook with live =SUM() formulas or a clean A4 PDF statement filtered to any month or All Time.',
                ],
            },
        ],
    },
]

ARTICLES_BY_SLUG = {item['slug']: item for item in ARTICLES}
