# kāma Historical Classifier Evaluation Report

- **Evaluated At:** `2026-12-27T14:20:48Z`
- **Classifier Version:** `1.0.0`
- **Git Commit SHA:** `f53c2343d0b4f7fa3e453541d2bb1ae2a09ff1d4`

## Summary
- **Newspaper pages processed:** 3
- **Candidate regions evaluated:** 398
- **Confirmed job candidates:** 96
- **Routed to `review_required`:** 20
- **Rejected as non-jobs:** 282
- **Extracted job records:** 96
- **OCR errors:** 0

## Ground-Truth Metrics
- **Status:** NOT AVAILABLE
- **Note:** Awaiting human ground-truth labels in ground-truth-worksheet.json (excluded/unlabelled: 398)

## Confidence Distribution
- `0.35-0.59`: 20
- `0.60-0.79`: 32
- `0.80-1.00`: 346

## Common Rejection Reasons
- No employment indicators found: 113
- Property indicators matched (1): 67
- Property indicators matched (2): 48
- Property indicators matched (3): 22
- Business/tender indicators matched (1): 9
- Service advertisement indicators matched (1) without hiring intent: 5
- Property indicators matched (4): 5
- Low OCR coherence; high symbol/noise ratio: 4
- Matrimonial indicators matched (1): 3
- Course/training promotion matched (1) without faculty hiring: 2

## Common Review Reasons
- Below confirmation threshold; marked for review: 20
- Ambiguous 'wanted' without clear job role or requirements: 1

## Confirmed Job Candidates (96)
- **2026-12-24-r072** (`2026-12-24.jpg`, bbox `[1551, 4829, 448, 312]`, clf=`0.99`): **Pharmacy** | OCR: `Urgently required Pharmacy Sales Staff for D’Mello Chemist.and Druggist, Cavelossim. Minimum 2 year experience. Salary Rs. 15,000/- onwards.`
- **2026-12-24-r073** (`2026-12-24.jpg`, bbox `[1551, 5152, 448, 344]`, clf=`0.62`): **Day/ Night Reception** | OCR: `Required. Day/ Night Reception salary. 17000, Roomboys Salary 15000, Assistants. cooks ‘Salary 17000, Breakfast ‘cook: partime. Contact Mayf`
- **2026-12-24-r075** (`2026-12-24.jpg`, bbox `[1551, 5862, 448, 230]`, clf=`0.92`): **Field officer** | OCR: `Urgently Required Field officer, tion available: Phone 7507481397, 9777343241, 9096353001`
- **2026-12-24-r077** (`2026-12-24.jpg`, bbox `[2050, 389, 449, 355]`, clf=`0.93`): **caretaker for elderly lady** | OCR: `Wanted caretaker for elderly lady in Margao. Contact- 9665004715 2026036801 Wanted half day office assistant (10 to 1 p.m.) at Panjim for ty`
- **2026-12-24-r079** (`2026-12-24.jpg`, bbox `[2048, 916, 453, 189]`, clf=`0.62`): **Housekeeping Staff (Male/** | OCR: `2026056944: Hiring Housekeeping Staff (Male/ dates aged 21-40 years preferred, with preference for applicants: from`
- **2026-12-24-r081** (`2026-12-24.jpg`, bbox `[2050, 1503, 449, 191]`, clf=`0.7`): **Need an Accountant Area- Navelim Margoa Goa Expected salary** | OCR: `Need an Accountant Area- Navelim Margoa Goa Expected salary depends on the experience but above 15000. call 9763558340 2026036948`
- **2026-12-24-r083** (`2026-12-24.jpg`, bbox `[2050, 1706, 449, 496]`, clf=`0.78`): **We re Hiring Visa Executive fravel Diaries— Margao, Goa Looking** | OCR: `We re Hiring Visa Executive fravel Diaries— Margao, Goa Looking for a responsible, detail-oriented candidate to handle visa processing, docu`
- **2026-12-24-r084** (`2026-12-24.jpg`, bbox `[2050, 2214, 449, 191]`, clf=`0.8`): **Male; Female -Gook, Assistant Cooks for A. International** | OCR: `Wanted Male; Female -Gook, Assistant Cooks for A. International Cafe Chain. In Panjim. Contact 2026036963:`
- **2026-12-24-r085** (`2026-12-24.jpg`, bbox `[2050, 2416, 449, 191]`, clf=`0.97`): **Urgent requirement for** | OCR: `Urgent requirement for - dishwasher/ kitchen helper - waiterfor a restaurant in Panjim contact number 9767319454 2026036976`
- **2026-12-24-r086** (`2026-12-24.jpg`, bbox `[2050, 2619, 449, 431]`, clf=`0.85`): **a Receptionist tor** | OCR: `Urgently hiring a Receptionist tor a Hotel near Madgaon Railway Station. Contact: 8147408517 2026036977 Wanted for Hotel at Margao 1. Assist`
- **2026-12-24-r087** (`2026-12-24.jpg`, bbox `[2048, 2741, 453, 183]`, clf=`0.73`): **Housekeepina(female) 4. Room** | OCR: `202003569 // Wanted for Hotel at Margao 1. Assistant receptionist (Male) 2. Assistant accounts clerk(Female) 3. Housekeepina(female) 4. Room`
- **2026-12-24-r088** (`2026-12-24.jpg`, bbox `[2050, 3061, 449, 317]`, clf=`0.8`): **Driver irom panjim Area** | OCR: `wanted Driver irom panjim Area Contact 8308108395 Siddhanath Hallmarking Centre, Margao requires Male ./ Female candidate, 1 Nos. Contact:`
- **2026-12-24-r089** (`2026-12-24.jpg`, bbox `[2050, 3390, 449, 584]`, clf=`0.85`): **a. Boy for Grocery shop** | OCR: `wanted a. Boy for Grocery shop, cete Goa. Cont No:. 8378972023 Urgent requirements: for: 5 ‘star hotel calangute: Housekeeping- Room Boy— Ma`
- **2026-12-24-r090** (`2026-12-24.jpg`, bbox `[2050, 3986, 449, 469]`, clf=`0.85`): **tandoor cook kitchen** | OCR: `Wanted tandoor cook kitchen helper and dish washer for om fast food in Quepem’call.. 9834592117 We are Looking for.a Responsible and Hardwor`
- **2026-12-24-r091** (`2026-12-24.jpg`, bbox `[2050, 4467, 449, 229]`, clf=`0.99`): **Young Female** | OCR: `Urgently Required Young Female Front Office Assistant. Day Job, Attractive Salary offered. Freshers Welcome too. Contact Hotel Miramar on 98`
- **2026-12-24-r092** (`2026-12-24.jpg`, bbox `[2050, 4707, 449, 191]`, clf=`0.85`): **Counter Sales Boys and** | OCR: `Wanted Counter Sales Boys and sales Girls staying in and around Panjim. Contact Tel. Nos. 9011937381 / 7875237942. 2026037058`
- **2026-12-24-r096** (`2026-12-24.jpg`, bbox `[2050, 5669, 449, 382]`, clf=`0.67`): **Staff at Verna Goa. 1)** | OCR: `Required Staff at Verna Goa. 1) sales Executives Automobiles- Traveller Marketing. 2) Electrical Technicians Generators and Solar Power. 3) `
- **2026-12-24-r097** (`2026-12-24.jpg`, bbox `[2550, 149, 481, 190]`, clf=`0.88`): **a Male or Female experienced** | OCR: `Wanted a Male or Female experienced Pharmacist for a wellknown pharmacy with attractive salary package. Contact:9545363063 2026037071`
- **2026-12-24-r098** (`2026-12-24.jpg`, bbox `[2550, 351, 481, 229]`, clf=`0.88`): **Drivers for Star Hotels** | OCR: `Wanted Drivers for Star Hotels Panjim Salary in hand 20000 + PF and ES! 4500 Life Guard Salary 20000 + ESI PF-4500. Contact: 9326114585/ 982`
- **2026-12-24-r100** (`2026-12-24.jpg`, bbox `[2550, 832, 481, 267]`, clf=`0.99`): **beauticians tor** | OCR: `Urgently required beauticians tor Candidates with: minimum 2 years experience may. ‘contact | 2026037088.`
- **2026-12-24-r101** (`2026-12-24.jpg`, bbox `[2550, 1110, 481, 229]`, clf=`0.67`): **a Dental Assistant for a** | OCR: `Required a Dental Assistant for a Clinic in Curtorim. No Qualification required. Interested candidates can contact 8412065145 (Preferably in`
- **2026-12-24-r105** (`2026-12-24.jpg`, bbox `[2549, 1993, 452, 186]`, clf=`0.88`): **Driver for goods carrier** | OCR: `202603 /Q9D Wanted Driver for goods carrier with Professional licence, in or around Margao, Salary 17,000/-. Contact 9764480501/`
- **2026-12-24-r107** (`2026-12-24.jpg`, bbox `[2550, 2745, 481, 343]`, clf=`0.93`): **live-in Nanny/** | OCR: `Urgently wanted live-in Nanny/ maid for Catholic family in Dubai experienced to care for 1year old baby, handle housework and cooking. Visa,`
- **2026-12-24-r109** (`2026-12-24.jpg`, bbox `[2550, 3340, 481, 229]`, clf=`0.88`): **Experienced’ English** | OCR: `Wanted Experienced’ English : Stewards for a Restaurant in : Calangute. Salary Rs 18000 with : food and accommodation Contact: : 9890036403 `
- **2026-12-24-r110** (`2026-12-24.jpg`, bbox `[2550, 3580, 481, 306]`, clf=`0.62`): **A small Goan Family Is Looking** | OCR: `A small Goan Family Is Looking : For A Couple, (Man To Drive Car & : Wife For House Work). A Fully Fur- : nished House Will Be Given For The`
- **2026-12-24-r111** (`2026-12-24.jpg`, bbox `[2550, 3898, 481, 229]`, clf=`0.8`): **Looking for an Office sitaif to** | OCR: `Looking for an Office sitaif to : Maintain Paperwork; Accounts and : coale Velsao/ MES etc Contact :`
- **2026-12-24-r114** (`2026-12-24.jpg`, bbox `[2550, 4734, 481, 229]`, clf=`0.93`): **Urgently Experienced** | OCR: `Wanted Urgently Experienced : Full-Time and Part-Time Wait- : ers, Cooks and Helpers Colva : salcete Goa Contact: : 9860858248 2026037174 $`
- **2026-12-24-r116** (`2026-12-24.jpg`, bbox `[2550, 5215, 481, 316]`, clf=`0.85`): **sales Executive Female** | OCR: `Wanted sales Executive Female - in Stationery Store at St. Cruz, Goa. : Contact - 8/66624314 : 2026037177 * Wanted Barista / Store Handling `
- **2026-12-25-r077** (`2026-12-25.jpg`, bbox `[1541, 4967, 448, 312]`, clf=`0.92`): **Pharmacy** | OCR: `Urgently required Pharmacy Sales Staff for D’Mello Chemist and Druggist, Cavelossim. Minimum 2 15,000/--onwards. 8855928664.`
- **2026-12-25-r079** (`2026-12-25.jpg`, bbox `[1541, 5646, 448, 229]`, clf=`0.97`): **Field officer** | OCR: `Urgently Required Field officer, security lady. guard Accommodation.available: Phone 7507481397, 9777343241, 9096353001`
- **2026-12-25-r080** (`2026-12-25.jpg`, bbox `[1538, 5845, 452, 223]`, clf=`0.93`): **Truck/ Tempo Driver** | OCR: `20260363 /9 Wanted Truck/ Tempo Driver, Event Lighting/ Sound Techs, Event Helpers for an Event Tech Company in Taleigao. Freshers can apply`
- **2026-12-25-r083** (`2026-12-25.jpg`, bbox `[2040, 874, 449, 267]`, clf=`0.85`): **Housekeeping(female) 4. Roomboys** | OCR: `Wanted for Hotel at Margao 1. Assistant receptionist (Male) 2. Assistant accounts clerk(Female) 3. Housekeeping(female) 4. Roomboys Contact/`
- **2026-12-25-r084** (`2026-12-25.jpg`, bbox `[2040, 1153, 449, 317]`, clf=`0.8`): **Driver trom Panjim Area** | OCR: `Wanted Driver trom Panjim Area Contact 8308108395 2026037025 Siddhanath Hallmarking Centre, Margao requires Male / Female candidate, 1 Nos. `
- **2026-12-25-r085** (`2026-12-25.jpg`, bbox `[2040, 1481, 449, 585]`, clf=`0.99`): **a Boy for Grocery shop** | OCR: `Wanted a Boy for Grocery shop, Minimum 8th pass in Navelim Salcete Goa. Cont No:. 8378972023 2026037036 Urgent requirements for: 5 star hote`
- **2026-12-25-r086** (`2026-12-25.jpg`, bbox `[2040, 2077, 449, 470]`, clf=`0.85`): **tandoori! cook kitchen** | OCR: `Wanted tandoori! cook kitchen helper and dish washer for om fast food in Quepem call.. 9834592117 2026037052 We are Looking for a Responsibl`
- **2026-12-25-r087** (`2026-12-25.jpg`, bbox `[2040, 2558, 449, 229]`, clf=`0.8`): **Young. female** | OCR: `Urgently Required Young. female Front Office-Assistant: Day Job; At- Welcome too: Contact Hotel Mira-`
- **2026-12-25-r088** (`2026-12-25.jpg`, bbox `[2040, 2799, 449, 191]`, clf=`0.85`): **Counter sales Boys and** | OCR: `Wanted Counter sales Boys and Panjim. Contact. Tel. Nos. 2026037058:`
- **2026-12-25-r091** (`2026-12-25.jpg`, bbox `[2040, 3482, 449, 381]`, clf=`0.67`): **Staff at Verna Goa. 1)** | OCR: `Required Staff at Verna Goa. 1) sales Executives Automobiles- Traveller Marketing. 2) Electrical Technicians Generators and Solar Power. 3) `
- **2026-12-25-r092** (`2026-12-25.jpg`, bbox `[2040, 3876, 449, 191]`, clf=`0.88`): **a Male or Female experienced** | OCR: `Wanted a Male or Female experienced Pharmacist for a wellknown pharmacy with attractive salary package. Contact:9545363063 2026037071`
- **2026-12-25-r093** (`2026-12-25.jpg`, bbox `[2040, 4078, 449, 229]`, clf=`0.76`): **Drivers jor star hotels** | OCR: `wanted Drivers jor star hotels and ESI 4500 Life Guard Salary 20000: + ESI PF-4500.. Contact: 202603 2086:`
- **2026-12-25-r094** (`2026-12-25.jpg`, bbox `[2040, 4319, 449, 229]`, clf=`0.97`): **Field officer;** | OCR: `Urgently Required Field officer; security lady’ guard Accommodation available Phone: 7507483697, 2026037087:`
- **2026-12-25-r095** (`2026-12-25.jpg`, bbox `[2040, 4559, 449, 267]`, clf=`0.99`): **beauticians for** | OCR: `Urgently required beauticians for Candidates: with minimum. 2 years 8208544315/ 9604952111`
- **2026-12-25-r096** (`2026-12-25.jpg`, bbox `[2040, 4838, 449, 229]`, clf=`0.67`): **a Dental Assistant tor a** | OCR: `Required a Dental Assistant tor a Clinic: in Curtorim:. No ‘Qualification required. Interested candidates ‘can contact 8412065145 (Preferabl`
- **2026-12-25-r098** (`2026-12-25.jpg`, bbox `[2040, 5280, 449, 229]`, clf=`0.93`): **experience** | OCR: `Urgently wanted experience housekeeping staff plus female receptionist to work for a guesthouse in utorda. Contact 9112242233, 9552924 /56 2`
- **2026-12-25-r100** (`2026-12-25.jpg`, bbox `[2038, 5712, 453, 156]`, clf=`0.8`): **Driver for: goods catrier** | OCR: `Wanted Driver for: goods catrier with Professional licence, in or Contact 9764480501/`
- **2026-12-25-r102** (`2026-12-25.jpg`, bbox `[2540, 369, 472, 231]`, clf=`0.88`): **Experienced’ English** | OCR: `Wanted Experienced’ English stewards for a Restaurant in Calangute. Salary Rs 18000 with food and accommodation Contact: 9890036403 20260371`
- **2026-12-25-r104** (`2026-12-25.jpg`, bbox `[2540, 931, 472, 231]`, clf=`0.97`): **Looking for an Office Staff to** | OCR: `Looking for an Office Staff to Maintain Paperwork, Accounts and Excel in and around Cortalim /Sancoale Velsao/ MES etc Contact:- 9762709440 `
- **2026-12-25-r107** (`2026-12-25.jpg`, bbox `[2540, 1736, 472, 193]`, clf=`0.93`): **Urgently Experienced** | OCR: `Wanted Urgently Experienced Full-Time and Part-Time Waiters, Gooks and Helpers Colva Salcete Goa Contact: 9860858248 2026037174`
- **2026-12-25-r111** (`2026-12-25.jpg`, bbox `[2540, 3015, 472, 270]`, clf=`0.93`): **team member, shift heads** | OCR: `Wanted team member, shift heads for Marc Brown cake shop and cafe at Gogol, Margao. Morning and evening shift vacancies. Attractive oalary a`
- **2026-12-25-r112** (`2026-12-25.jpg`, bbox `[2540, 3296, 472, 347]`, clf=`0.8`): **— Live-in Christian Housekeeper/ Maid Looking for a Christian** | OCR: `Wanted— Live-in Christian Housekeeper/ Maid Looking for a Christian lady to stay in and take care of household duties in and around Panjim, `
- **2026-12-25-r113** (`2026-12-25.jpg`, bbox `[2540, 3655, 472, 424]`, clf=`0.81`): **Office Executive, Receptionist Clerk, Marketing Executive** | OCR: `Wanted Office Executive, Receptionist Clerk, Marketing Executive, Tele Caller & Office Boy-Girl. Salary around 15000 to 25000, Timings 9 to `
- **2026-12-25-r114** (`2026-12-25.jpg`, bbox `[2540, 4091, 472, 307]`, clf=`0.8`): **urgently Pizza maker** | OCR: `Wanted urgently Pizza maker male/ female who has the knowledge on Pizza cooking on woodfire. Also require one Helper. Near Christo Rie Chape`
- **2026-12-25-r115** (`2026-12-25.jpg`, bbox `[2540, 4410, 472, 192]`, clf=`0.85`): **cook waiter Dishwasher** | OCR: `Wanted cook waiter Dishwasher house Maid in around panjim food accommodations provided call 9822102472 2026037210`
- **2026-12-25-r116** (`2026-12-25.jpg`, bbox `[2540, 4614, 472, 385]`, clf=`0.99`): **O01 Trained Graduate** | OCR: `Wanted O01 Trained Graduate Teacher with B.A., B.Ed. (Eng/Soc ocience) against CCL. 2) 01 Art Education Instructor (Western Music) with Grad`
- **2026-12-25-r117** (`2026-12-25.jpg`, bbox `[2540, 5011, 472, 231]`, clf=`0.85`): **Margao** | OCR: `Wanted D.Pharm or B.Pharm candidate to work in Royal Hospital, Margao. Contact 8308800237 or sendCVonroyalhosptalm argao@gmail.com. 20260372`
- **2026-12-25-r118** (`2026-12-25.jpg`, bbox `[2540, 5253, 472, 154]`, clf=`0.99`): **looking for civil engineer with 3-9** | OCR: `looking for civil engineer with 3-9 years of experience in south goa contact 9/76/88 /7549 2026037277`
- **2026-12-25-r119** (`2026-12-25.jpg`, bbox `[2540, 5419, 472, 269]`, clf=`0.97`): **Requirement for sales Marketing** | OCR: `Requirement for sales Marketing Location: Zuarinagar. Plot No. D-2, 28, GIDC Industrial Estate Zuarinagar, Sancoale Goa- 403726 Interested C`
- **2026-12-25-r120** (`2026-12-25.jpg`, bbox `[2540, 5700, 472, 193]`, clf=`0.85`): **Female Dental Assistant /** | OCR: `Wanted Female Dental Assistant / Receptionist for Dental Clinic in Margao from in or around Margao 9423058084 / 8408021651. 2026037284`
- **2026-12-25-r122** (`2026-12-25.jpg`, bbox `[3039, 126, 451, 271]`, clf=`0.8`): **from Margao Railway Station. Food** | OCR: `Wanted Urgently Waiter/ Waltress to Furtado Restaurant Sernabatim, South Goa. Five Kilometers from Margao Railway Station. Food and Accommod`
- **2026-12-25-r123** (`2026-12-25.jpg`, bbox `[3039, 421, 451, 233]`, clf=`0.99`): **Looking for Data Entry Operator** | OCR: `Looking for Data Entry Operator. Fresher. 12 Passed. and Above. Around Margao Colva Surrounded Aréa. For Supermarket in Golva. 94m to Bom “C`
- **2026-12-25-r125** (`2026-12-25.jpg`, bbox `[3039, 1017, 451, 328]`, clf=`0.97`): **staff below position** | OCR: `202605 4209, Urgent Hiring staff below position from: Goa, Calangute- Hotel., Front office Associate, Room Boy/ Tandoor .cook;. F&B Steward `
- **2026-12-25-r126** (`2026-12-25.jpg`, bbox `[3039, 1359, 451, 284]`, clf=`0.93`): **Experienced Waiter Altchnen** | OCR: `Experienced Waiter Altchnen Helper & Security wanted for a Restaurant In South Goa. good salary. Food. & Accommodation ‘provided. Call 96577`
- **2026-12-25-r127** (`2026-12-25.jpg`, bbox `[3039, 1657, 451, 161]`, clf=`0.8`): **a Driver to drive Automatic. Gar‘around Margao** | OCR: `wanted a Driver to drive Automatic. Gar‘around Margao. Contact: | 2026037299:`
- **2026-12-25-r128** (`2026-12-25.jpg`, bbox `[3039, 1833, 451, 489]`, clf=`0.99`): **Apex: Packing Products Pvt Lid** | OCR: `Apex: Packing Products Pvt Lid, Kundaim Industrial Estate Goa. is hiring Trainee Machine Operator- Production, Qualification-ITI/ Diploma/ G`
- **2026-12-25-r129** (`2026-12-25.jpg`, bbox `[3041, 1915, 448, 156]`, clf=`0.96`): **Trainee. Machine Operator** | OCR: `hiring Trainee. Machine Operator- Production, Qualification-ITI/ Diploma/ Graduate (BCom/ BSc/ BA). Freshers: only: Looking for smart.&`
- **2026-12-25-r131** (`2026-12-25.jpg`, bbox `[3039, 2716, 451, 188]`, clf=`0.99`): **Kitchen Helpers for Gatering Business in Benaulim. Salary** | OCR: `Wanted Kitchen Helpers for Gatering Business in Benaulim. Salary will be provided on daily basis. Contact: 9822128906, 83990703309.`
- **2026-12-25-r132** (`2026-12-25.jpg`, bbox `[3039, 2928, 451, 369]`, clf=`0.99`): **Accounts Assistant B** | OCR: `202603 (314 Wanted Accounts Assistant B. Com Graduate Having 2-3 years’ Experience with Knowledge of Tally, GST returns etc for office in Pa`
- **2026-12-25-r133** (`2026-12-25.jpg`, bbox `[3039, 3312, 451, 406]`, clf=`0.96`): **Computer naraware & Networking Engineer, with** | OCR: `Urgently Wanted Computer naraware & Networking Engineer, with Knowledge of hardware Trouble- Shooting, Networking, CCTV, etc. Qualification `
- **2026-12-25-r134** (`2026-12-25.jpg`, bbox `[3039, 3732, 451, 285]`, clf=`0.99`): **oales Gum Office Assistant (Male/** | OCR: `oales Gum Office Assistant (Male/ Female) for office in Panaji/ Verna. Graduate with 1yr exp. or fresher may apply, Send resume @ scs. consu`
- **2026-12-26-r082** (`2026-12-26.jpg`, bbox `[2038, 681, 450, 312]`, clf=`0.85`): **SITUATIONS VACANT** | OCR: `| SITUATIONS VACANT | Urgently required Pharmacy oales Staff for D’Mello Chemist and Druggist, Cavelossim. Minimum 2 year experience. Salary`
- **2026-12-26-r083** (`2026-12-26.jpg`, bbox `[2038, 1005, 450, 230]`, clf=`0.97`): **Field officer** | OCR: `Urgently Required Field officer, security supervisor, security guard, security lady guard Accommodation available Phone 7507481397, 97773432`
- **2026-12-26-r086** (`2026-12-26.jpg`, bbox `[2038, 1807, 450, 192]`, clf=`0.88`): **an Office Assistant (F)** | OCR: `Wanted an Office Assistant (F) with experience to work for an OTfice in Quepem. Contact: 17174059762 / 7774059757. 2026036951`
- **2026-12-26-r087** (`2026-12-26.jpg`, bbox `[2038, 2011, 450, 395]`, clf=`0.99`): **a Boy for Grocery shop** | OCR: `Wanted a Boy for Grocery shop, Minimum 8th pass in Navelim Salcete Goa. Cont No:. 8378972023 2026037036 Urgently Required Young Female Front`
- **2026-12-26-r089** (`2026-12-26.jpg`, bbox `[2038, 2698, 450, 191]`, clf=`0.97`): **Office Staff (F)** | OCR: `Urgently required Office Staff (F) - Sales/ Computer billing @ Pharma Wholesale Margao - 5 post. WhatsApp CV on: 9579651779 2026037073`
- **2026-12-26-r090** (`2026-12-26.jpg`, bbox `[2038, 2901, 450, 230]`, clf=`0.97`): **Field officer** | OCR: `Urgently Required. Field officer, security lady guard Accommodation available Phone 7507483697, 7507481397, 9096353001.`
- **2026-12-26-r093** (`2026-12-26.jpg`, bbox `[2038, 3549, 450, 307]`, clf=`0.67`): **Urgently -wanied Jive-in Nanny/** | OCR: `Urgently -wanied Jive-in Nanny/ maid for Catholic family. in Dubai experienced ‘to care. for 1year old ing. Visa, stay & food provided. Goan`
- **2026-12-26-r094** (`2026-12-26.jpg`, bbox `[2038, 3868, 450, 231]`, clf=`0.62`): **Indian. Ghinese Cook with experience. required for a. Restaurant In** | OCR: `Indian. Ghinese Cook with experience. required for a. Restaurant In South Goa.. Food & Accommoda- 7499406765`
- **2026-12-26-r095** (`2026-12-26.jpg`, bbox `[2038, 4110, 450, 230]`, clf=`0.88`): **Experienced = English** | OCR: `Wanted Experienced = English stewards for a Restaurant in Calangute. Salary Rs 18000 with food and accommodation Contact: 9890036403 2026037`
- **2026-12-26-r096** (`2026-12-26.jpg`, bbox `[2038, 4352, 450, 307]`, clf=`0.92`): **A small Goan Family Is Looking** | OCR: `A small Goan Family Is Looking For A Couple, (Man: To Drive Car & Wife For House Work). A Fully. Fur- 7020699427`
- **2026-12-26-r097** (`2026-12-26.jpg`, bbox `[2038, 4670, 450, 230]`, clf=`0.97`): **Looking for an Office staff to** | OCR: `Looking for an Office staff to Maintain. Paperwork, Accounts and 9762709440`
- **2026-12-26-r099** (`2026-12-26.jpg`, bbox `[2038, 5154, 450, 191]`, clf=`0.85`): **Urgently Experienced** | OCR: `Wanted Urgently Experienced Cooks and Helpers Colva Salcete Goa Contact: 9860858248 2026037174:`
- **2026-12-26-r103** (`2026-12-26.jpg`, bbox `[2539, 431, 449, 273]`, clf=`0.99`): **team member, shift heads** | OCR: `Wanted team member, shift heads for Marc Brown cake shop and cafe at Gogol, Margao. Morning and evening shift vacancies. Attractive salary a`
- **2026-12-26-r104** (`2026-12-26.jpg`, bbox `[2539, 717, 449, 273]`, clf=`0.97`): **to BOI ATM, St. Inez, Panaji- Goa** | OCR: `Wanted: data entry operator/ office assistant Walk-in Interview Location: Gi Meera Residency, Next to BOI ATM, St. Inez, Panaji- Goa Contact`
- **2026-12-26-r106** (`2026-12-26.jpg`, bbox `[2539, 1406, 449, 430]`, clf=`0.81`): **Office Executive, Receptionist Clerk, Marketing Executive** | OCR: `Wanted Office Executive, Receptionist Clerk, Marketing Executive, Tele Caller & Office Boy-Girl. Salary around 15000 to 25000, Timings 9 to `
- **2026-12-26-r107** (`2026-12-26.jpg`, bbox `[2539, 1848, 449, 314]`, clf=`0.8`): **urgently: Pizza, maker** | OCR: `Wanted urgently: Pizza, maker edge on Pizza cooking on woodfiré. Also. require oné: Helper: Near Christo Rie Chapel, Betalbatim. Please cont`
- **2026-12-26-r108** (`2026-12-26.jpg`, bbox `[2539, 2174, 449, 195]`, clf=`0.85`): **cook waiter Dishwasher** | OCR: `Wanted cook waiter Dishwasher house Maid in around panjim food accommodations provided call 9822102472 2026037210`
- **2026-12-26-r109** (`2026-12-26.jpg`, bbox `[2539, 2382, 449, 234]`, clf=`0.85`): **Margao** | OCR: `Wanted D.Pharm or B.Pharm candidate to work in Royal Hospital, Margao. Contact 8308800237 or send CVonroyalhosptalm argao@gmail.com. 2026037`
- **2026-12-26-r110** (`2026-12-26.jpg`, bbox `[2539, 2628, 449, 285]`, clf=`0.85`): **office boy (Margao)** | OCR: `wanted office boy (Margao) contact 9822685843, 8668377300. looking for civil engineer with 3-5 contact 9767887549 -`
- **2026-12-26-r111** (`2026-12-26.jpg`, bbox `[2539, 2926, 449, 273]`, clf=`0.97`): **Requirement for sales. Marketing** | OCR: `Requirement for sales. Marketing Location: Zuarinagar. Plot No. D-2, 28, GIDC Industrial Estate Zuariterested Candidates. Call: 2026037278`
- **2026-12-26-r112** (`2026-12-26.jpg`, bbox `[2539, 3211, 449, 195]`, clf=`0.85`): **Female Dental Assistant /** | OCR: `Wanted Female Dental Assistant / Receptionist for Dental Clinic in Margao from in or around Margao 9423058084 / 8408021651. 2026037284`
- **2026-12-26-r113** (`2026-12-26.jpg`, bbox `[2539, 3419, 449, 312]`, clf=`0.8`): **from Margao Railway Station. Food** | OCR: `Wanted Urgently Waiter/ Wailtress to Furtado Restaurant Sernabatim, South Goa. Five Kilometers from Margao Railway Station. Food and Accommo`
- **2026-12-26-r117** (`2026-12-26.jpg`, bbox `[2539, 4641, 449, 273]`, clf=`0.97`): **staff below position** | OCR: `Urgent Hiring staff below position from Goa, Calangute- Hotel. Front office Associate, Room _ Boy/ Chambermaid, Indian/ Tandoor cook, F&B St`
- **2026-12-26-r118** (`2026-12-26.jpg`, bbox `[2539, 4927, 449, 273]`, clf=`0.93`): **Experienced Waiter ,Kitchen** | OCR: `Experienced Waiter ,Kitchen Helper & Security wanted for a Restaurant In South Goa. good salary. Food & Accommodation provided. Call 9657/19`
- **2026-12-26-r119** (`2026-12-26.jpg`, bbox `[2539, 5212, 449, 313]`, clf=`0.81`): **Martins; rarm Fresh, Margao** | OCR: `Martins; rarm Fresh, Margao needs Delivery: Driver, Salary. 22k; Part time. Stores: Assistant- salary 12k (8.30 to 2:30).-Both should be on `
- **2026-12-26-r120** (`2026-12-26.jpg`, bbox `[2539, 5537, 449, 353]`, clf=`0.96`): **Office Assistant M/F** | OCR: `Wanted Office Assistant M/F B.Com Graduate. knowledge of MS Word, Excel, website browsing, handle day-to-day inventory related to electric b`
- **2026-12-26-r121** (`2026-12-26.jpg`, bbox `[2539, 5902, 449, 234]`, clf=`0.99`): **Kitchen Helpers. jor Gatering Business in Benaulim: Salary** | OCR: `wanted Kitchen Helpers. jor Gatering Business in Benaulim: Salary will be provided.on daily basis: Contact: 9822128906,`

## Review Required Candidates (20)
- **2026-12-24-r063** (`2026-12-24.jpg`, bbox `[1551, 2501, 448, 311]`, clf=`0.35`): reasons=`Ambiguous 'wanted' without clear job role or requirements, Below confirmation threshold; marked for review` | OCR: `BEROLERTIESWIANIEDS Wanted to purchase plot, part Verna, Nuvem, Majorda, Raia: clear title, Direct ‘owners -contact 2026035872`
- **2026-12-24-r076** (`2026-12-24.jpg`, bbox `[2050, 149, 449, 179]`, clf=`0.35`): reasons=`Below confirmation threshold; marked for review` | OCR: `wanted [ruck Yempo Driver, Event Lighting/‘Sound Techs, Event Helpers for an Event Tech Company`
- **2026-12-24-r078** (`2026-12-24.jpg`, bbox `[2050, 755, 449, 191]`, clf=`0.58`): reasons=`Below confirmation threshold; marked for review` | OCR: `Wanted rielper Girl for printing press in: Margao. Age-below 35 yrs. Timings: 9.30am:to 6:00pm. Con- 2026036944.`
- **2026-12-24-r093** (`2026-12-24.jpg`, bbox `[2050, 4909, 449, 229]`, clf=`0.59`): reasons=`Below confirmation threshold; marked for review` | OCR: `Night recepiionist:cum Bar Assistant Waiter and Waiter cum Roomcandolim. Pls. contact 2026037060.`
- **2026-12-24-r099** (`2026-12-24.jpg`, bbox `[2550, 591, 481, 229]`, clf=`0.59`): reasons=`Below confirmation threshold; marked for review` | OCR: `Urgentiy Required Field officer, security supervisor, security guard, security lady guard Accommodation available Phone 7507483697, 15074813`
- **2026-12-24-r102** (`2026-12-24.jpg`, bbox `[2550, 1351, 481, 191]`, clf=`0.58`): reasons=`Below confirmation threshold; marked for review` | OCR: `Wanted ariver to arive tourist buses, for feel goa ‘tours and travals, attractive salary plus commission, contact owner 9822581353 202603709`
- **2026-12-24-r103** (`2026-12-24.jpg`, bbox `[2550, 1553, 481, 229]`, clf=`0.5`): reasons=`Below confirmation threshold; marked for review` | OCR: `Urgently wanted. experience housekeeping staff plus female rein utorda. Contact 9112242233, 9552924756 2026037091`
- **2026-12-24-r104** (`2026-12-24.jpg`, bbox `[2550, 1793, 481, 230]`, clf=`0.58`): reasons=`Below confirmation threshold; marked for review` | OCR: `Wanted Part time female for a Advocate cum. Notary .at Borda Margao. Preferably staying in 9075940361. 2026037095`
- **2026-12-24-r106** (`2026-12-24.jpg`, bbox `[2550, 2275, 481, 458]`, clf=`0.42`): reasons=`Below confirmation threshold; marked for review` | OCR: `Wanted ‘(one) Jrained Undergraduate’ Teacher B.A, B.Ed. to teach English & Social Science on cancy caused due to Extra Ordinary view on 30:1`
- **2026-12-24-r115** (`2026-12-24.jpg`, bbox `[2550, 4974, 481, 229]`, clf=`0.5`): reasons=`Below confirmation threshold; marked for review` | OCR: `Required. AG Wechanics— Hl with 2-3 years: experience and Drivers’ : with HMV/ LMV passenger badge: : for a resort in. South Goa. Contact :`
- **2026-12-25-r082** (`2026-12-25.jpg`, bbox `[2040, 443, 449, 420]`, clf=`0.53`): reasons=`Below confirmation threshold; marked for review` | OCR: `Wanted jemale executive for company based ‘near ‘municipal ing masters: degree in: Arts/ ¢omdistinction at masters level. Salary 40000/- ‘pe`
- **2026-12-25-r089** (`2026-12-25.jpg`, bbox `[2040, 3001, 449, 229]`, clf=`0.59`): reasons=`Below confirmation threshold; marked for review` | OCR: `Night receptionisi.cum Bar Assistant Waiter and Waiter cum Roomboy for.a guesthouse: at Dando, candolim. — Pls contact 9920943182. 202603706`
- **2026-12-25-r097** (`2026-12-25.jpg`, bbox `[2040, 5078, 449, 191]`, clf=`0.58`): reasons=`Below confirmation threshold; marked for review` | OCR: `wanted ariver to arive tourist els, attractive salary: plus.commission, contact owner 9822581353`
- **2026-12-25-r099** (`2026-12-25.jpg`, bbox `[2040, 5521, 449, 191]`, clf=`0.58`): reasons=`Below confirmation threshold; marked for review` | OCR: `Wanted Part time female for a Aqvocate cum Notary at Borda Margao. Preferably staying in around Margao. Contact: 9075940361. 2026037095`
- **2026-12-25-r130** (`2026-12-25.jpg`, bbox `[3039, 2336, 451, 365]`, clf=`0.58`): reasons=`Below confirmation threshold; marked for review` | OCR: `Wanted. ‘Office Assistant M/F B.Com Graduate: knowledge of MS Word, Excel, website’ browsing, handle day-to-day inventory related gao . Fres`
- **2026-12-25-r136** (`2026-12-25.jpg`, bbox `[3039, 4416, 451, 229]`, clf=`0.54`): reasons=`Below confirmation threshold; marked for review` | OCR: `Merry Ohristmas to all of us Nri Ceitron C3 ( topmodel) 2023 ,white only 2/1538km 24kmpit abs airbags ps pw cd cl showroom condition (exchan`
- **2026-12-26-r084** (`2026-12-26.jpg`, bbox `[2037, 1235, 453, 192]`, clf=`0.42`): reasons=`Below confirmation threshold; marked for review` | OCR: `Wanted. Truck/ Tempo. Driver, Event Lighting/Sound Techs;.Event 2806014400`
- **2026-12-26-r091** (`2026-12-26.jpg`, bbox `[2037, 3131, 453, 157]`, clf=`0.42`): reasons=`Below confirmation threshold; marked for review` | OCR: `Wanted. Driver for. goods carrier with. Professional licence; in or Contact 9764480501/`
- **2026-12-26-r100** (`2026-12-26.jpg`, bbox `[2038, 5357, 450, 307]`, clf=`0.5`): reasons=`Below confirmation threshold; marked for review` | OCR: `Hiring driver: Full-Time stati. for language:. Accommodation: provided. Send. resume: on WhatsApp`
- **2026-12-26-r102** (`2026-12-26.jpg`, bbox `[2539, 146, 449, 273]`, clf=`0.54`): reasons=`Below confirmation threshold; marked for review` | OCR: `Driver required jor home: use: heperience in Driving-Automati¢ Cars Must have: Valid: Driving License Margao: Contact: 9823611006`
