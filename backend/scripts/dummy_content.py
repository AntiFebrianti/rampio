# =========================
# ISI DATA DUMMY (dipakai scripts/dummy_data.py). Skenario disusun dari fitur aplikasi Anda sendiri.
# Status, nama orang, dan issue-nya KARANGAN, bukan hasil tes sebenarnya.
#
# Sit    : (application, section, module, tab, judul, tipe P/N/E, priority, langkah, expected, hasil P/F/O/C, actual)
# Issues : (nomor SIT asal atau 0, judul, category, severity, priority, status, root cause category, root cause, solution, remarks)
# Uat    : nomor SIT yang disalin ke UAT
# vLOGS  : log tambahan untuk mencoba tombol "Log baru": (nama, kode, jenis, [(judul, penjelasan, module, status, solusi, media, aktivitas, jam)])
# =========================
vPROJECTS = {
    'MYF': {
        'People': ('QA Finance', 'Developer Finance', 'Pengguna A'),  # penguji, developer, pihak client
        'Sit': [
            ('myfinaa Web', 'Account', 'Login', '', 'Sign in with a valid username and password', 'P', 'Critical', 'Open the login page|Enter a valid username and password|Click Login', 'The Overview page opens', 'P'),
            ('myfinaa Web', 'Account', 'Login', '', 'Lock login after five wrong passwords', 'N', 'High', 'Open the login page|Enter a wrong password five times|Try again with the correct password', 'Login is locked for 3 minutes and a countdown message appears', 'P'),
            ('myfinaa Web', 'Account', 'Forgot Password', '', 'Reject an OTP code older than 2 minutes', 'N', 'High', 'Request a reset code|Wait more than 2 minutes|Enter the code', 'The code is rejected and a new one can be requested', 'P'),
            ('myfinaa Web', 'Setup', 'Wallets & Accounts', '', 'Add a cash wallet with an opening balance', 'P', 'High', 'Open Wallets & Accounts|Add a wallet of type CASH|Enter an opening balance|Save', 'The wallet appears with the correct balance', 'P'),
            ('myfinaa Web', 'Setup', 'Wallets & Accounts', '', 'Refuse to archive a wallet that still has a balance', 'N', 'High', 'Choose a wallet with a balance|Click Archive', 'The wallet stays active and the message asks to move the rest first', 'F', 'The message appears, but the amount shown is not the current balance'),
            ('myfinaa Web', 'Setup', 'Users & Settings', 'Initial Setup', 'Finish the initial setup', 'P', 'High', 'Set the go-live date|Enter opening balances|Click Finish Setup', 'The balances before go-live are locked', 'P'),
            ('myfinaa Web', 'Plan the month', 'Installments & Bills', '', 'Pay a credit card bill in full', 'P', 'Critical', 'Open Installments & Bills|Choose an unpaid bill|Pay the full amount', 'The bill becomes paid and the wallet balance goes down', 'P'),
            ('myfinaa Web', 'Plan the month', 'Savings Goals', '', 'Refuse a withdrawal above the saved amount', 'N', 'High', 'Choose a goal|Enter a withdrawal above the saved amount|Save', 'The withdrawal is refused and the available amount is shown', 'P'),
            ('myfinaa Web', 'Plan the month', 'Budgets & Expense Cap', '', 'Show a warning when spending passes the cap', 'E', 'Medium', 'Set an expense cap|Add expenses until the cap is passed', 'A warning appears and the numbers match the transactions', 'O'),
            ('myfinaa Web', 'Day to day', 'Income & Expense', '', 'Record an expense from a chosen wallet', 'P', 'Critical', 'Open Income & Expense|Enter the date, category, amount and wallet|Save', 'The expense is listed and the wallet balance goes down', 'P'),
            ('myfinaa Web', 'Day to day', 'Income & Expense', '', 'Reject a transaction dated in the future', 'N', 'High', 'Enter an expense dated tomorrow|Save', 'The transaction is refused with a clear message', 'P'),
            ('myfinaa Web', 'Day to day', 'Transfers', '', 'Refuse a transfer between the same wallet', 'N', 'Medium', 'Choose the same wallet for From and To|Save', 'The message asks to choose two different wallets', 'P'),
            ('myfinaa Web', 'Day to day', 'Transfers', '', 'Void a settlement sent by the partner', 'N', 'Medium', 'Open a settlement sent by the partner|Click Void', 'Only the sender can void it', 'O'),
            ('myfinaa Web', 'Month end', 'Period Closing', 'Reconcile', 'Compare the real balance with the app', 'P', 'High', 'Open Period Closing|Enter the real balance of each wallet|Check the difference', 'The difference is shown for each wallet', 'F', 'The difference has the wrong sign for credit cards'),
            ('myfinaa Web', 'Month end', 'Period Closing', '', 'Block edits in a closed period', 'N', 'Critical', 'Close the current period|Edit an old transaction in it', 'The edit is refused', 'O'),
            ('Email Notification', '', 'Bill Reminder', '', 'Send a reminder before the due date', 'P', 'Medium', 'Create a bill that is almost due|Run the reminder job', 'One email arrives with the correct amount and date', 'O'),
            ('Email Notification', '', 'Password Reset', '', 'Send the reset code to the registered email', 'P', 'High', 'Request a reset code|Check the inbox', 'The email arrives and the code works', 'P'),
            ('myfinaa Web', 'Setup', 'Wallets & Accounts', '', 'Rename a wallet that already has transactions', 'P', 'Medium', 'Open Wallets & Accounts|Rename a wallet that has transactions|Save', 'The new name appears in old and new transactions', 'P'),
            ('myfinaa Web', 'Setup', 'Users & Settings', 'Categories', 'Refuse a duplicate category name', 'N', 'Medium', 'Open Categories|Add a category that already exists|Save', 'The category is refused and the existing one is mentioned', 'F', 'A second category with the same name is created'),
            ('myfinaa Web', 'Setup', 'Users & Settings', 'Categories', 'Move transactions before deleting a category', 'E', 'Medium', 'Choose a category in use|Click Delete|Choose a replacement', 'All transactions move to the replacement category', 'O'),
            ('myfinaa Web', 'Plan the month', 'Budgets & Expense Cap', '', 'Copy the budget from last month', 'P', 'Medium', 'Open Budgets|Click copy from last month', 'The amounts match last month and can still be changed', 'P'),
            ('myfinaa Web', 'Plan the month', 'Installments & Bills', '', 'Pay only part of a bill', 'E', 'High', 'Choose an unpaid bill|Enter less than the full amount|Save', 'The remaining amount is still shown as unpaid', 'F', 'The bill is marked as paid in full'),
            ('myfinaa Web', 'Plan the month', 'Savings Goals', '', 'Reach a savings goal exactly', 'E', 'Low', 'Save the exact remaining amount', 'The goal is shown as reached and accepts no more money', 'O'),
            ('myfinaa Web', 'Day to day', 'Income & Expense', '', 'Filter transactions by date and category', 'P', 'Medium', 'Choose a date range|Choose a category', 'Only matching transactions are listed and the total is correct', 'P'),
            ('myfinaa Web', 'Day to day', 'Income & Expense', '', 'Attach a receipt to an expense', 'P', 'Low', 'Open an expense|Attach a receipt photo|Save', 'The receipt can be opened again from the expense', 'C'),
            ('myfinaa Web', 'Day to day', 'Transfers', '', 'Record a transfer with an admin fee', 'E', 'High', 'Choose two wallets|Enter an amount and a fee|Save', 'The fee is taken from the sending wallet only', 'P'),
            ('myfinaa Web', 'Month end', 'Period Closing', '', 'Reopen a closed period', 'P', 'High', 'Open a closed period|Click Reopen|Confirm', 'Transactions in the period can be edited again', 'O'),
            ('myfinaa Web', 'Month end', 'Reports', 'Monthly', 'Compare the report total with the transactions', 'P', 'Critical', 'Open the monthly report|Add up the transactions manually', 'Both totals are the same', 'P'),
            ('myfinaa Web', 'Month end', 'Reports', 'Yearly', 'Export the yearly report', 'P', 'Low', 'Open the yearly report|Click Export', 'The file opens in Excel and the totals match', 'C'),
        ],
        'Issues': [
            (5, 'Archive message shows an old balance', 'Formula', 'Major', 'High', 'IN PROGRESS', '', '', '', 'Web'),
            (14, 'Reconcile difference has the wrong sign for credit cards', 'Formula', 'Critical', 'Critical', 'READY FOR RETEST', 'Code / Logic Defect', 'Credit card debt is stored as a negative balance but compared as a positive one', 'Compare both values with the same sign'),
            (0, 'Add a yearly summary report', 'New Report', 'N/A', 'Low', 'OPEN'),
            (0, 'Category names should be in Indonesian', 'Not an issue', 'N/A', 'Low', 'CLOSED', '', '', '', 'Labels are in English by design'),
            (19, 'Two categories can have the same name', 'Error', 'Minor', 'Medium', 'REOPENED', 'Code / Logic Defect', 'The name check ignores upper and lower case', 'Compare names without upper and lower case'),
            (22, 'Partial payment closes the whole bill', 'Process', 'Critical', 'High', 'OPEN'),
            (0, 'Old wallet name still shows in the filter', 'Dashboard', 'Low', 'Low', 'DONE', 'Configuration', 'The filter list was cached', 'Refresh the list after a wallet is renamed'),
            (0, 'Archive message shows an outdated amount', 'Error', 'Major', 'Medium', 'CLOSED', '', '', '', 'Same problem as the first issue'),
        ],
        'Uat': [1, 4, 7, 10, 14, 18, 24],
    },
    'WED': {
        'People': ('QA Wedding', 'Developer Wedding', 'Tamu Contoh'),  # penguji, developer, pihak client
        'Sit': [
            ('Undangan Tamu', '', 'Cover', '', 'Open the invitation from a personal link', 'P', 'Critical', 'Open the personal link|Click the button to open the invitation', 'The guest name is correct and the invitation opens', 'P'),
            ('Undangan Tamu', '', 'Cover', '', 'Open the invitation with an invalid link', 'N', 'High', 'Change one letter in the link|Open it', 'A clear message appears and no guest data is shown', 'P'),
            ('Undangan Tamu', '', 'RSVP', 'Perorangan', 'Confirm attendance with the number of guests', 'P', 'Critical', 'Choose Hadir|Choose the number of guests|Send', 'The confirmation is saved and shown again when the link is reopened', 'P'),
            ('Undangan Tamu', '', 'RSVP', 'Grup', 'Each group member fills in their own name', 'P', 'High', 'Open a group link on two phones|Fill in a different name on each|Send', 'Both answers are stored separately', 'F', 'The second answer replaces the first one'),
            ('Undangan Tamu', '', 'Ucapan', '', 'Limit a wish to 400 characters', 'E', 'Medium', 'Write a wish of 401 characters|Send', 'The wish is refused and the limit is explained', 'P'),
            ('Undangan Tamu', '', 'Ucapan', '', 'A new wish replaces the old one from the same guest', 'P', 'Medium', 'Send a wish|Send a different wish from the same link', 'Only the newest wish is shown', 'P'),
            ('Undangan Tamu', '', 'Wedding Gift', '', 'Copy a bank account number', 'P', 'Medium', 'Open Wedding Gift|Click copy', 'The correct number is copied', 'P'),
            ('Undangan Tamu', '', 'Mode Interaktif', '', 'Switch back to the original invitation', 'P', 'Low', 'Open Mode Interaktif|Choose the original version', 'The original invitation opens without losing the RSVP', 'O'),
            ('Undangan Tamu', '', 'Album Tamu', 'Unggah', 'Refuse a video file', 'N', 'Medium', 'Open the album|Choose a video file', 'Only photos are accepted and the message is clear', 'P'),
            ('Dashboard Admin', 'Tamu', 'Tamu & Kontak', 'Import', 'Import guests from Excel', 'P', 'High', 'Open Tamu & Kontak|Choose the filled-in template|Check the preview|Import', 'All valid rows are added and wrong rows are listed', 'P'),
            ('Dashboard Admin', 'Tamu', 'Tamu & Kontak', 'Import', 'Refuse a file with more than 1,000 rows', 'E', 'Medium', 'Prepare a file with 1,001 rows|Import it', 'The import is refused and the limit is explained', 'O'),
            ('Dashboard Admin', 'Tamu', 'Kirim WhatsApp', '', 'Open WhatsApp with the correct message', 'P', 'High', 'Choose a guest|Click send', 'WhatsApp opens with the guest name and personal link', 'P'),
            ('Dashboard Admin', 'Konten', 'Kisah & Galeri', '', 'Change the order of gallery photos', 'P', 'Low', 'Open Kisah & Galeri|Move a photo|Reload the invitation', 'The new order is shown in the invitation', 'O'),
            ('Dashboard Admin', 'Interaksi Tamu', 'Ucapan', '', 'Hide a wish from the invitation', 'P', 'Medium', 'Open Ucapan|Hide one wish|Open the invitation', 'The wish is no longer shown to guests', 'P'),
            ('Dashboard Admin', 'Interaksi Tamu', 'Album Tamu', '', 'Delete a photo that is still visible', 'N', 'Medium', 'Choose a visible photo|Click permanent delete', 'The app asks to hide the photo first', 'P'),
            ('Dashboard Admin', 'Lainnya', 'Sistem', 'Kategori', 'Delete a category that is still in use', 'N', 'Medium', 'Choose a category with guests|Click delete', 'The category stays and the message asks to move its guests', 'P'),
        ],
        'Issues': [
            (4, 'Second group answer replaces the first one', 'Error', 'Critical', 'Critical', 'IN PROGRESS'),
            (0, 'Cover photo is cropped on a small phone', 'Cosmetic', 'Minor', 'Medium', 'DONE', 'Configuration', 'The focus point was not set for portrait screens', 'Set the focus point of the cover photo'),
            (0, 'Add a menu to print table numbers', 'New Requirement', 'N/A', 'Low', 'CLOSED', '', '', '', 'Guests have no numbered tables'),
        ],
        'Uat': [1, 3, 4, 7, 12],
    },
    'MYV': {
        'People': ('QA Vault', 'Developer Vault', 'HRD Contoh'),  # penguji, developer, pihak client
        'Sit': [
            ('MyVault Web', 'Account', 'Register', '', 'Create an account with an email code', 'P', 'Critical', 'Fill in the form|Enter the code from the email|Create a PIN', 'The account is created and the vault opens', 'P'),
            ('MyVault Web', 'Account', 'Login', '', 'Lock the account after five wrong passwords', 'N', 'High', 'Enter a wrong password five times|Try the correct password', 'Login is locked for 15 minutes', 'P'),
            ('MyVault Web', 'Account', 'Unlock with PIN', '', 'Stop trusting the device after five wrong PINs', 'N', 'Critical', 'Open a trusted device|Enter a wrong PIN five times', 'The PIN no longer works and the password is required', 'P'),
            ('MyVault Web', 'Vault', 'My Files', '', 'Upload a file by drag and drop', 'P', 'High', 'Open a folder|Drag a PDF into it', 'The file is uploaded and can be opened', 'P'),
            ('MyVault Web', 'Vault', 'My Files', '', 'Refuse a file above 25 MB', 'E', 'High', 'Choose a file above 25 MB|Upload it', 'The upload is refused and the limit is explained', 'F', 'The upload runs to the end before the message appears'),
            ('MyVault Web', 'Vault', 'Shared Folder', '', 'See a file added by the other user', 'P', 'High', 'User A adds a file to the shared folder|User B opens the folder', 'User B sees the new file', 'P'),
            ('MyVault Web', 'Vault', 'Trash', '', 'Restore a deleted file to its folder', 'P', 'Medium', 'Delete a file|Open Trash|Restore it', 'The file returns to the original folder', 'P'),
            ('MyVault Web', 'Vault', 'Trash', '', 'Remove files older than 30 days', 'E', 'Medium', 'Prepare a file deleted 31 days ago|Open Trash', 'The file is no longer listed', 'O'),
            ('MyVault Web', 'Share', 'Share Folder', '', 'Create a share link with chosen files only', 'P', 'Critical', 'Choose a folder|Tick the files to show|Set 14 days|Create the link', 'Only the ticked files appear in the link', 'P'),
            ('MyVault Web', 'Settings', 'Devices', '', 'Remove another device', 'P', 'High', 'Open Settings, Devices|Remove a device|Use that device again', 'The removed device must sign in again', 'O'),
            ('MyVault Web', 'Settings', 'Storage', 'Backup', 'Restore the database from a backup', 'P', 'Critical', 'Open Settings, Storage|Choose a backup|Restore it', 'The data matches the backup date', 'O'),
            ('Halaman HRD', '', 'Open Link', '', 'Open a valid share link without an account', 'P', 'Critical', 'Open the link in a private window|Open one file', 'The files can be viewed and downloaded but not changed', 'P'),
            ('Halaman HRD', '', 'Open Link', '', 'Open an ended share link', 'N', 'High', 'Open a link after its end date', 'No file is shown and an extension can be requested', 'F', 'The page stays blank on the first visit'),
            ('Halaman HRD', '', 'Request Extension', '', 'Request an extension only once', 'E', 'Medium', 'Request an extension|Try to request again', 'The second request is refused', 'O'),
        ],
        'Issues': [
            (5, 'Size limit is checked too late', 'Process', 'Minor', 'Medium', 'OPEN'),
            (13, 'Ended link shows a blank page on the first visit', 'Error', 'Major', 'High', 'READY FOR RETEST', 'Code / Logic Defect', 'The page waits for file data that is never sent', 'Show the ended page before loading files'),
            (0, 'Use a neutral address for shared links', 'Security', 'Major', 'High', 'DONE', 'Configuration', 'The old address showed the owner name', 'Moved to a neutral address'),
        ],
        'Uat': [1, 4, 9, 12, 13],
    },
    'ANT': {
        'People': ('QA Portfolio', 'Developer Portfolio', 'Pengunjung'),  # penguji, developer, pihak client
        'Sit': [
            ('Portfolio Anti', '', 'Navbar', '', 'Change the language between English and Indonesian', 'P', 'High', 'Open the site|Change the language', 'All sections change language', 'P'),
            ('Portfolio Anti', '', 'Projects', '', 'Enlarge a project screenshot', 'P', 'Medium', 'Open Projects|Click a screenshot|Close it', 'The image opens large and closes again', 'P'),
            ('Portfolio Anti', '', 'Certificates', '', 'Move through certificates with next and previous', 'P', 'Medium', 'Open Certificates|Click next|Click previous', 'The cards change and return to the first page', 'P'),
            ('Portfolio Anti', '', 'Certificates', '', 'Show all certificates, then show less', 'P', 'Low', 'Click show all|Click show less', 'All cards appear, then only the first page', 'P'),
            ('Portfolio Anti', '', 'Contact', '', 'Hide a contact without a value', 'E', 'Medium', 'Empty one contact in the data|Open Contact', 'The empty contact is not shown', 'O'),
            ('Portfolio Anti', '', 'Back to Top', '', 'Return to the top of the page', 'P', 'Low', 'Scroll to the bottom|Click the button', 'The page returns to the top', 'P'),
        ],
        'Issues': [
            (0, 'Add a download button for the CV', 'New Requirement', 'N/A', 'Medium', 'DONE', 'Requirement Gap', 'The button was not in the first design', 'Added the button to the contact section'),
        ],
        'Uat': [1, 3],
    },
    'ASE': {
        'People': ('QA Portfolio', 'Developer Portfolio', 'Pengunjung'),  # penguji, developer, pihak client
        'Sit': [
            ('Portfolio Asep', '', 'Navbar', 'Theme', 'Switch between dark and light theme', 'P', 'High', 'Open the site|Click the theme button', 'All sections stay readable in both themes', 'F', 'One label is hard to read in the light theme'),
            ('Portfolio Asep', '', 'Case Studies', '', 'Open each case study', 'P', 'High', 'Open Case Studies|Choose each item', 'The content matches the chosen item', 'P'),
            ('Portfolio Asep', '', 'Experience', '', 'Open and close an experience', 'P', 'Low', 'Click one experience|Click it again', 'The details open and close', 'P'),
            ('Portfolio Asep', '', 'Contact', '', 'Open the email link', 'P', 'Medium', 'Open Contact|Click the email', 'The email app opens with the correct address', 'O'),
        ],
        'Issues': [
            (1, 'Label is hard to read in the light theme', 'Cosmetic', 'Low', 'Low', 'OPEN'),
        ],
        'Uat': [1, 2],
    },
}

# Project contoh yang belum masuk testing: skenarionya sudah ditulis, belum ada yang dites
vPROJECTS['MSC'] = {
    'People': ('QA Sample', 'Developer Sample', 'Key User'),
    'Sit': [
        ('Sample Web', 'Account', 'Login', '', 'Sign in with a valid account', 'P', 'Critical', 'Open the login page|Enter a valid account|Click Login', 'The home page opens', 'O'),
        ('Sample Web', 'Account', 'Login', '', 'Refuse a wrong password', 'N', 'High', 'Open the login page|Enter a wrong password|Click Login', 'A clear message appears and the user stays signed out', 'O'),
        ('Sample Web', 'Data', 'Data Upload', '', 'Upload a valid file', 'P', 'Critical', 'Open Data Upload|Choose a valid file|Click Upload', 'All rows are saved and the total is correct', 'O'),
        ('Sample Web', 'Data', 'Data Upload', '', 'Refuse a file with a missing column', 'N', 'High', 'Remove one column from the file|Upload it', 'Nothing is saved and the missing column is named', 'O'),
        ('Sample Web', 'Planning', 'Plan Input', '', 'Change a monthly number', 'P', 'High', 'Open Plan Input|Change one month|Save', 'The yearly total follows the change', 'O'),
        ('Sample Web', 'Planning', 'Plan Input', '', 'Block changes after the plan is approved', 'N', 'High', 'Approve a plan|Try to change a number', 'The change is refused', 'O'),
        ('Sample Web', 'Report', 'Summary Report', '', 'Compare the report with the input', 'P', 'Critical', 'Open the report|Compare it with Plan Input', 'Both totals are the same', 'O'),
        ('Sample Web', 'Report', 'Summary Report', 'Export', 'Export the report to Excel', 'P', 'Medium', 'Open the report|Click Export', 'The file opens and the totals match', 'O'),
    ],
    'Issues': [],
    'Uat': [],
}

vLOGS = {
    'MYF': [
        ('Log Training', 'TRN', 'OTHER', [
            ('Users cannot find the Copy budget button', 'Three users asked where the button is during the training.', 'Budgets & Expense Cap', 'DONE', 'Added a label next to the icon'),
            ('Request a short guide for Period Closing', 'Users forget the order of the steps.', 'Period Closing', 'OPEN'),
            ('The date field shows the month first', 'The date looks like 12/05 instead of 05/12 on one laptop.', 'Income & Expense', 'PASSED', 'Changed the browser language of the laptop'),
        ]),
        ('Hypercare', 'HYP', 'SUPPORT', [
            ('Reminder email arrives twice', 'One user received the same reminder two times on Monday.', 'Installments & Bills', 'IN PROGRESS', '', 'Chat', 'Checked the job log and found two schedules', '3'),
            ('Reset the password of a locked user', 'The user forgot the password after a holiday.', 'Users & Settings', 'PASSED', 'Reset the password and explained the lock rule', 'Call', 'Verified the user and reset the account', '0.5'),
        ]),
    ],
}

# Risk & Issue: (jenis, isinya, sejak n hari lalu, batasnya n hari lagi, akibat, cara selesai, priority, status). Open Item tidak punya akibat dan cara selesai
vRISKS = {
    'MYF': [
        ('Open Item', 'Final list of users for the handover', 6, -1, '', '', 'High', 'OPEN'),
        ('Risk', 'Decision on extending the support period', 3, 12, 'Support ends without an owner for open issues', 'Discuss in the next weekly meeting', 'Medium', 'IN PROGRESS'),
        ('Issue', 'Access to the production mail server', 40, -30, 'Reminder emails cannot be tested', 'Access received on time', 'High', 'CLOSED'),
    ],
    'MYV': [
        ('Issue', 'Sample files above 25 MB have not arrived', 9, 2, 'SIT for the size limit is delayed, and UAT starts later', 'Client uploads the files to the shared folder', 'High', 'OPEN'),
        ('Risk', 'Key user is on leave during the UAT', 5, 8, 'The UAT session has no tester for two days', 'Client appoints a replacement tester', 'Medium', 'MONITORED'),
        ('Risk', 'New requests during UAT', 12, 20, 'The go-live date moves back', 'New requests are listed and discussed after go-live', 'High', 'MONITORED'),
        ('Open Item', 'Approval of the neutral address for shared links', 5, 8, '', '', 'Critical', 'OPEN'),
        ('Open Item', 'User list for the handover', 11, -1, '', '', 'Medium', 'OPEN'),
        ('Open Item', 'Mail server account for the notifications', 7, 3, '', '', 'High', 'IN PROGRESS'),
        ('Open Item', 'Review of the design document', 20, -8, '', '', 'Medium', 'CLOSED'),
    ],
    'ASE': [('Open Item', 'New profile photo', 4, 10, '', '', 'Low', 'OPEN')],
    'MSC': [
        ('Issue', 'Master data for the planning module is late', 14, -4, 'Development of Plan Input stops, and SIT moves back', 'Key user sends the data', 'Critical', 'OPEN'),
        ('Open Item', 'Master data for the planning module', 14, -4, '', '', 'Critical', 'OPEN'),
    ],
}
