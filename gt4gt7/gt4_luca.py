"""Luca's Cafe lines for the GT4 career books: (Learn More on the book's page, when you start it).

Learn More is a bit of background on the event. Never name a prize car in here: the "hide prize
cars" option doesn't change these lines. Two lines of about 115 characters fit in the speech box:
gt4_halls.luca_lines breaks them, best after a sentence.
"""

LUCA: dict[str, tuple[str, str]] = {
    "sunday_cup": (
        "Ah, the Sunday Cup. People finish their coffee, put a helmet on and race the car they drove here in. I've "
        "seen champions begin on a grid just like this one, usually somewhere near the back.",
        "Pick something light, learn the lines, and enjoy it. Every great driver ran a Sunday Cup once."),
    "ff_challenge": (
        "Putting the engine and the driven wheels at the same end left more room for people and shopping. Nobody "
        "expected it to be this much fun. The front tyres do all the work here, so be kind to them.",
        "Brake in a straight line and don't fight the understeer. Patience wins FF races."),
    "fr_challenge": (
        "Engine in front, driven wheels at the back. The front tyres steer, the rear tyres push, and each has one job "
        "to do. Many drivers fall in love with this layout and never look at another.",
        "Feel the rear move under you and keep it tidy. That balance is what this series is about."),
    "4wd_challenge": (
        "For years people thought four-wheel drive was for farmers. Then Audi took it rallying in the 1980s, and "
        "suddenly everybody wanted it. Watch what these cars do on the way out of a slow corner.",
        "All that grip makes it easy to go in too fast. Brake early, then put the power down hard."),
    "mr_challenge": (
        "Racing cars moved their engines behind the driver around 1960, and they never moved back. With the weight in "
        "the middle a car turns eagerly. Sometimes more eagerly than you asked for.",
        "Smooth inputs, especially off the throttle. Get it right and an MR car feels like it rotates around you."),
    "kcar_cup": (
        "Japan's kei cars exist because of a rulebook: a strict limit on size and engine, in return for cheaper "
        "motoring. Give engineers a tight limit and they become very creative. Give them a race track and it becomes "
        "very funny.",
        "Carry your speed and never waste it. In a car this small, a lost corner is a lost race."),
    "spider_roadster": (
        "Why is an open car called a spider? Ask three Italians and you'll hear four stories. I only know that a "
        "corner feels faster when you can smell the grass next to it.",
        "Light cars with soft tops love a flowing track. Drive it like a Sunday morning, only faster."),
    "sports_truck": (
        "Somebody once asked who would win if the delivery drivers raced each other. This is the answer. The kitchen "
        "staff and I never miss it.",
        "High centre of gravity, heavy brakes. Slow in, fast out, and mind the lean in the corners."),
    "clubman_cup": (
        "There are no trucks with sponsor names here, just a trailer, a toolbox and a friend who promised to help. "
        "Club racing keeps this whole sport alive. Some of the best racing I ever saw had twenty people watching.",
        "Clean racing wins here. Take your chances in the braking zones and keep your nose clean."),
    "tuning_gp": (
        "A factory builds a car that suits everybody. A tuner builds one that suits nobody but its driver, and then "
        "starts again. In every small workshop there's someone who is sure the next version will be the good one.",
        "Any car may enter, on any tyres. Take one off the street, tune it your way, and show the big names what it can do."),
    "na_sport": (
        "Without a turbo an engine has only one way to make more power, and that's to breathe better and spin faster. "
        "It answers your foot at once, and it sings while doing it. The purists have a point.",
        "Keep the revs up and the momentum high. NA cars reward precision more than bravery."),
    "turbo_sport": (
        "A turbo takes the exhaust that other engines throw away and uses it to push more air in. It's free power, "
        "they say. The early ones made you wait for it, and then it all arrived at once.",
        "Get on the throttle early so the boost arrives where you need it. Timing is everything here."),
    "boxer_spirit": (
        "In a boxer engine the pistons lie flat and punch outwards, like two boxers touching gloves. That's where the "
        "name comes from. It keeps the weight low, and it gives the car a voice you recognise with your eyes closed.",
        "Boxer cars like to be driven with confidence. Trust the balance and carry speed through the turns."),
    "world_classics": (
        "Somebody saved every one of these cars. They found it in a barn, searched for parts and spent far too much "
        "money. The best way to thank them is to drive it properly.",
        "Treat these old cars gently. Narrow tyres and drum-era brakes need respect, but they reward a smooth driver."),
    "world_compact": (
        "Every country has its own small car that everybody's aunt used to drive. Here they finally meet and settle "
        "who had the best aunt.",
        "Tight tracks, close racing. Late braking and clean exits will get you through the pack."),
    "supercar_festival": (
        "These are the cars children pin on the wall. They're too low, too wide and too loud, and nobody has ever "
        "needed one. That's the whole point of a dream.",
        "Huge power, huge speeds. Respect the braking zones and let the car do the talking on the straights."),
    "gt_world_championship": (
        "Everything you've driven so far was leading here. Ten rounds, the best cars and drivers who don't make "
        "gifts. Win this one and there'll be a table with your name on it, for as long as I run this café.",
        "This is the big one. Prepare your best car, stay consistent, and fight for every round."),
    "gt_all_stars": (
        "The cars on this grid come from the great years at Le Mans, when they passed 400 km/h on the long straight and "
        "the drivers simply got on with it. Imagine them all turning up on the same weekend.",
        "Every car on this grid has won something big. Bring your fastest machine and your best driving."),
    "dream_car": (
        "What if your favourite road car went racing, with nobody there to say no? No budget, no practical questions, "
        "just wide tyres and a big wing. Most of these never ran at Le Mans. Here they get their chance.",
        "These race cars are somebody's dream. Ten rounds of the wildest racing in the hall, so be ready for anything."),
    "like_the_wind": (
        "One race, a very long straight and your right foot. It sounds simple. But at that speed the air feels like a "
        "wall, and small movements of the hand become big ones.",
        "Just you, the fastest cars there are, and a very long straight. Hold your breath and keep your foot down."),
    "pd_cup": (
        "This one is named after the people who built the world we're driving in. They love cars a little too much, "
        "and they notice every detail. So drive tidily, somebody is surely watching.",
        "No racing slicks here, so it's driver skill over grip. Show us what you've learned."),
    "formula_gtpart_1": (
        "Take away the roof, the doors and everything else that doesn't make a car faster, and this is what's left. "
        "Nothing brakes later or corners harder. Your neck will tell you all about it tomorrow.",
        "Formula cars have huge downforce and no forgiveness. Find the limit and stay on it, round after round."),
    "formula_gtpart_2": (
        "In the second half of a season everybody is tired, and everybody knows everybody else's tricks. This is "
        "where championships are really won. The fast drivers had their turn, now it's up to the strong ones.",
        "You've come this far, so finish it. Consistency over seven rounds is what makes a champion."),
    "circuit_tour": (
        "Every great circuit has its own character. Some are fast, some are cruel, and a few are both. People travel "
        "their whole lives to see these places. You get to race on them.",
        "Every track here has its own history. Learn each one and race it with respect."),
    "premium_lounge": (
        "These cars will take you to the opera in silence and home again rather quickly. I put out the good cups for "
        "this event. Please don't bring any gravel into the lounge.",
        "Elegant cars, but don't be fooled. This field races hard."),
    "all_american": (
        "America has big roads, long distances and cheap fuel, and its cars grew up to match. But don't think they "
        "only go straight. Some of them have beaten Europe's best at Le Mans.",
        "The Americans bring their racing cars to this one. Bring something with slicks, and be gentle with the rear tyres."),
    "stars_stripes": (
        "This is an old argument between Detroit's finest, and every few years somebody adds another hundred "
        "horsepower to it. I recommend ear plugs. I sell them, too.",
        "These cars hit hard on the straights. Win the braking zones and you'll win the race."),
    "hot_rod": (
        "Hot rodding began with young Californians, cheap old Fords and dry lake beds where nobody complained about "
        "the noise. No two cars were alike, because nobody could buy one finished.",
        "Hot rods are all about style, but this is still a race. Keep it pointed straight and enjoy the noise."),
    "muscle_car": (
        "The recipe was simple: take a mid-size car, add the biggest engine that fits and sell it to young people. "
        "Corners were not really part of the plan. That's your problem now.",
        "These cars want to go straight. Brake early, turn gently, and let the V8 do the rest."),
    "pan_euro": (
        "German precision, Italian passion and British stubbornness, all on one starting grid. "
        "Put them around a dinner table and it would take longer, but it would be just as loud.",
        "The finest engineering from Germany, Italy and Britain, all on one grid. Expect a fierce race."),
    "british_gt": (
        "The British idea of a grand tourer is to cross a continent before dinner and still look presentable. Beneath "
        "the leather and the good manners there has always been a racing car, waiting to be asked.",
        "British cars have a character all their own. Find their rhythm and they'll reward you."),
    "british_lightweight": (
        "Many of Britain's sports car makers started in a shed, with little money and a lot of rain. They couldn't "
        "afford big engines, so they built lighter cars. It turned out to be the better idea.",
        "Low weight means everything happens fast. Stay sharp and keep the momentum going."),
    "dtm": (
        "A modern touring car has kept little from the road except the badge and the headlights. In 2019 the DTM even "
        "went to Fuji to race the Super GT cars. Almost the same rules, not one language in common, and a fine weekend.",
        "The leaders here are a class of their own. Stay with them, look after your tyres, and wait for a mistake."),
    "dtm_classic": (
        "The DTM took the saloon cars you could see in any German street and made them fight door to door. Fans chose "
        "a brand and stayed loyal for life. A clean car at the finish meant you hadn't tried.",
        "Touring car racing is close and physical. Hold your line and don't be afraid to fight."),
    "la_festa": (
        "You'll forgive me if I get emotional about this one. An Italian car isn't finished when it works, it's "
        "finished when it's beautiful. If it also starts every morning, that's a bonus.",
        "Italian cars are about emotion as much as speed. Listen to that engine and enjoy every lap."),
    "euro_classic": (
        "Before wind tunnels and computers, a car was shaped by someone with a pencil and a good eye. That's why no "
        "two cars on this grid could be mistaken for each other.",
        "These cars are museum pieces, but they still want to race. Treat them kindly and they'll go the distance."),
    "euro_hot_hatch": (
        "Take a sensible family car, give it a proper engine and a few red stripes, and you can still carry a washing "
        "machine. Europe has been arguing about who makes the best one since the 1970s.",
        "Hot hatches love to be thrown into corners. Trail-brake, rotate the car, and get back on the power early."),
    "tous_france": (
        "The French held some of the very first motor races, in the 1890s, and even the words Grand Prix are theirs. "
        "They have always built cars their own way, and they won't apologise for it.",
        "French cars are light and playful. Enjoy them, and don't underestimate them."),
    "1000_miles": (
        "The Mille Miglia ran from Brescia to Rome and back, a thousand miles on open roads. In 1955 Stirling Moss "
        "did it in just over ten hours, with his navigator reading notes from a long paper roll. Nobody ever went "
        "faster.",
        "These are long races, so look after the car and keep a steady pace. Finishing is the first victory."),
    "schwarzwald_a": (
        "Schwarzwald means Black Forest: dark trees, winding roads and very good cake. In Liga A the powers are kept "
        "close, so excuses are hard to find.",
        "BMW against Mercedes against Audi, always. Show the German brands how it's done."),
    "schwarzwald_b": (
        "Liga B is where the forest gets darker. These are the cars that sit in the left lane of the autobahn with "
        "their lights on. On these tracks they finally get some corners to worry about.",
        "Five rounds and a lot of power. Learn the Ring, respect it, and go fast."),
    "japan_championship": (
        "Here the decades don't matter, only the flag. Every maker in Japan has its own idea of what a fast car "
        "should be, and its fans will explain it to you for as long as the coffee lasts.",
        "Japanese engineering at its best. Precise cars for a precise driver."),
    "all_japan_gt": (
        "Japan's top GT series began in the 1990s and is known today as Super GT. The cars look a little like the "
        "ones in the showroom, but underneath they are pure racing machines. The fans bring flags, and lunch.",
        "Super GT cars are fast and loud, and the fans love them. Give them a show."),
    "70s_classics": (
        "In the 1970s Japanese cars stopped being a curiosity and started winning races and customers all over the "
        "world. They had long noses, carburettors and a sound you can hear three streets away.",
        "These cars started a revolution. Drive them with the respect they deserve."),
    "80s_festival": (
        "Digital dashboards, boost gauges and turbo stickers on the doors. In the 1980s the future had arrived and it "
        "was very square. This was also when mountain roads became famous for more than their views.",
        "The 80s were wild and so are these cars. Have fun with them."),
    "90s_challenge": (
        "In the 1990s Japan's carmakers agreed to advertise no more than 280 horsepower. Let's say that not every "
        "engine had read the agreement. For many of my guests, this is still the best decade of them all.",
        "Some say Japan never built better driver's cars than this. Here's your chance to find out."),
    "japanese_compact": (
        "In crowded cities a small car isn't a compromise, it's an advantage. Japan's makers have spent decades "
        "fitting more and more car into less and less space, and it shows on a tight track.",
        "Small cars, small tracks, close racing. Every tenth counts."),
    "umbria": (
        "They closed the village for this one. Grandmothers are watching from the windows, and every wall is older "
        "than your country's speed limits. Please be careful with the flower pots, I know some of the owners.",
        "Stone walls and tight corners everywhere. Be precise, read the road, and stay out of trouble."),
    "capri": (
        "Lemon trees, blue water and a road that was built for donkeys. People come here to slow down. You're the "
        "exception, so enjoy the view for me, but only on the straights.",
        "Watch the corners, not the sea. It's all tarmac, once in each direction."),
    "george_v": (
        "Avenue George V is where Paris keeps its grand hotels. On an ordinary day you'd wait an hour in traffic "
        "here. Today there's nobody in your way, except the kerbs.",
        "City streets are unforgiving. Stay off the kerbs and keep it tidy."),
    "tsukuba_wet": (
        "Everybody in Japan knows Tsukuba, and every tuner has a lap time to brag about. In the rain those times are "
        "worth nothing. The driver who touches everything gently is the one who goes home happy.",
        "Be gentle with everything: throttle, brakes, steering. In the wet, smooth is fast."),
    "grand_canyon": (
        "It took a river millions of years to make this place. You have a few minutes, and a lot of dust. Out here "
        "the car should be sideways now and then, so don't let it worry you.",
        "Loose surface means slides. Use them, don't fight them, and keep the car pointing where you want to go."),
    "swiss_alps": (
        "Clean air, cowbells and gravel. The locals drive these roads every morning to deliver the milk, and I'm told "
        "some of them would beat us all. The cheese is excellent too.",
        "Mountain roads change all the time. Stay alert and don't take anything for granted."),
    "tahiti": (
        "They call it a maze, and it has earned the name. Every palm tree looks like the last one and every corner "
        "hides the next. If you smell the sea, you've probably gone too far.",
        "It really is a maze in there. Remember the corners and keep your rhythm."),
    "yosemite_1": (
        "Cathedral Rocks stand over the valley like an old church, and drivers go quiet when they first see them. "
        "Then the engines start. Short laps, loose dirt and no time for photographs.",
        "Short and sharp. Every lap is a sprint, so attack from the start."),
    "yosemite_2": (
        "The second trail goes further into the valley. By now you know how the dirt behaves, so the trail simply "
        "gives you more of it. Bears have right of way.",
        "More to learn this time. Take a lap to read the surface, then commit."),
    "whistler": (
        "An ice rink is a fine place for skates, so naturally somebody brought cars. Steer early, wait, and then wait "
        "a little more. I'll keep the hot chocolate ready.",
        "On snow, look far ahead and drive with your fingertips. Smooth and patient wins here."),
    "chamonix": (
        "Chamonix hosted the first Winter Olympics in 1924, and people have been sliding down this valley ever since. "
        "Now it's your turn. Look where you want to go, and not at the snowbank.",
        "Long straights on ice mean huge braking zones. Lift early and let the car settle."),
    "umbria_normal": (
        "Last time you met the walls. Now come the drivers who know every one of them by name. The bakery opens at "
        "five, by the way, and the baker says the first car past his window gets a free cornetto.",
        "The cars are quicker now, but the streets are just as narrow. Brake early and win it on the way out."),
    "umbria_hard": (
        "These are proper rally cars, built for special stages and not for shopping streets. The whole village has "
        "come out to watch. The priest moved the evening mass, and he never does that.",
        "Nobody gives you room here, so take it where it's offered. One clean pass beats three brave ones."),
    "capri_normal": (
        "The road hangs on the cliff like washing on a line. Bus drivers fold in their mirrors here and still finish "
        "their coffee on the way down. Try to look half as relaxed.",
        "The blind corners are the same for everybody. Learn which ones open up, and use them."),
    "capri_hard": (
        "The fastest rally cars of three decades, on a road where two scooters can hardly pass. Somebody thought this "
        "was a good idea, and I have to admit that it sounds wonderful from the terrace.",
        "All that power is only useful when the car points straight. Get it straight early, and go."),
    "george_v_normal": (
        "Paris sleeps, or it tries to. The hotel guests have complained about the noise, and then they came down in "
        "their slippers to watch. Even the doorman has picked a favourite.",
        "Everybody brakes late in Paris. Brake a little earlier, and be the first one back on the power."),
    "george_v_hard": (
        "A city block at night, and rally cars that spit fire when they change down. There's nothing quite like it. "
        "The Eiffel Tower is just behind those roofs, but you won't have time to see it.",
        "Short straights, hard stops. Keep the car calm under braking and the rest will follow."),
    "tsukuba_wet_normal": (
        "Proper racing cars this time, and the rain hasn't stopped. The marshals have been standing in it since "
        "morning with their flags. Give them a wave on your last lap, they've earned it.",
        "Racing tyres need heat, even in the rain. Build up to it, and stay away from the puddles."),
    "tsukuba_wet_hard": (
        "GT3 cars on two kilometres of wet asphalt. It's like dancing in a telephone box, with the lights off. On "
        "days like this a race is won by whoever is patient for the longest.",
        "There's no room and no grip, so don't hurry the throttle. Let the others make the mistakes."),
    "grand_canyon_normal": (
        "The dust from the car in front is the first thing you'll learn about today. The second is that a big drop "
        "doesn't care how good your qualifying was. Lovely sunset, though.",
        "Hang back out of the dust, look for the clean line, and pass where you can see."),
    "grand_canyon_hard": (
        "Once upon a time cars like these were called too fast for the forests. So people took them to the desert, "
        "where there's nothing to hit but the scenery. There's quite a lot of scenery.",
        "Turn in early, let the back come round, and stay on the power. Half measures don't work on gravel."),
    "swiss_alps_normal": (
        "The milk lorry has been asked to stay at home this morning. The farmer isn't happy, but his son is racing, "
        "so he's brought a folding chair and a very large bell.",
        "Up here every crest hides something. Keep the car straight over the top."),
    "swiss_alps_hard": (
        "Thin air, deep gravel and cars that were born for exactly this. The cows have seen it all before and won't "
        "even look up. The rest of the valley will be talking about it for a year.",
        "Be brave uphill and careful downhill. The mountain always gets the last word."),
    "tahiti_normal": (
        "You found your way out once, so they've sent faster people in after you. Somebody has moved the fallen "
        "coconuts to the side of the road. Most of them, anyway.",
        "By now you know the maze, so drive it from memory. The faster cars still have to turn."),
    "tahiti_hard": (
        "The islanders have hung up lanterns and brought food for three days. When the big rally cars come through, "
        "the birds all leave the trees at once. You'll hear why.",
        "Power gets you lost faster. Pick your corners, and never lift twice for the same one."),
    "yosemite_1_normal": (
        "The park rangers have put up new signs: slow down for deer. They made an exception for today, and the deer "
        "were told in advance. The dust takes until evening to settle.",
        "On a trail this short, the first corner is half the race. Be there early."),
    "yosemite_1_hard": (
        "The whole trail takes less time than it takes me to pour an espresso, and these cars make it feel shorter "
        "still. Don't blink. If you must blink, do it on the straight.",
        "There's no time to recover from a mistake here, so don't make the first one."),
    "yosemite_2_normal": (
        "The ruts are deeper now. Everyone who came through before you has left a groove in the road, and every "
        "groove goes to a slightly different place. Choose carefully.",
        "Follow the ruts when they help, and cross them quickly when they don't."),
    "yosemite_2_hard": (
        "At this end of the valley it's only trees, granite and the echo of engines. Campers have complained that it "
        "scares the bears. The bears haven't complained at all.",
        "The surface gets worse with every lap. Leave a little in reserve for the end."),
    "whistler_normal": (
        "The ice has been polished by everybody who slid over it before you. The hot chocolate is still warm, but the "
        "seats closest to the barrier are mysteriously empty.",
        "Studs or not, the ice decides. Slow hands, soft feet, and start turning before you need to."),
    "whistler_hard": (
        "Big engines on a frozen pond. If you had told my grandmother about this she would have locked the garage. "
        "The spectators count the pirouettes, so try not to give them any.",
        "Let the engine pull, don't let it push. The quietest car on the ice is usually the fastest."),
    "chamonix_normal": (
        "The snow ploughs were out at four this morning, and by eight the road was white again. The locals call that "
        "good weather. They also put chains on to fetch the newspaper.",
        "Find the snow with some grip in it, away from the polished ice. It's rarely the shortest way."),
    "chamonix_hard": (
        "Mont Blanc is looking down at you, and so is half the town. Drivers have come here for a hundred years to "
        "learn respect, and they all learned it at the same corner. You'll know which one.",
        "It's fast, it's white and it doesn't forgive. Trust your eyes more than your brakes."),
    "type_r_meeting": (
        "Type R began with the NSX in 1992. Honda took out everything that didn't help the driver and gave it red "
        "badges and Championship White paint, like its first winning Grand Prix car. Less comfort, more smiles.",
        "Keep the revs up and the VTEC singing. A Type R hates to be short-shifted."),
    "civic_race": (
        "The Civic arrived in 1972 as an honest little car for everyone. Then young people discovered how light it "
        "was and how much its engines loved to rev, and race tracks have been full of them ever since.",
        "Carry speed through the corners. In a Civic, momentum is worth more than power."),
    "club_re": (
        "There are no pistons here, just a rounded triangle spinning in a chamber. Many companies gave up on it. "
        "Mazda kept going, and in 1991 it won Le Mans with one. RE stands for Rotary Engine, and for being stubborn.",
        "A rotary loves the top of the rev range. Keep it spinning and enjoy the sound."),
    "nra_roadster": (
        "In Japan you can drive your Roadster to the circuit, race it and drive it home again. That was the idea of "
        "the NR-A: a road car ready for the party race. When all the cars are the same, there's only the driver left "
        "to blame.",
        "In a field this even, the late brakers win. Stay tidy and pick your moment."),
    "rx8_cup": (
        "A small rotary engine that spins to 9,000 rpm, set low and far back, and rear doors that open the wrong way. "
        "Only Mazda would build a family sports car like this. Keep it singing, it doesn't like to be lazy.",
        "The RX-8 rewards a smooth driver. Let the car flow and it will look after you."),
    "red_r_emblem": (
        "The first Skyline GT-R won some fifty races at home. Then the name slept for sixteen years, came back with "
        "the R32 and won every race it entered in its Japanese championship. That red R has to be earned.",
        "These are long races, so look after your tyres. The red R emblem has to go the distance."),
    "silvia_sisters": (
        "The Sileighty was born when drifters crashed the nose of their 180SX and bolted on a Silvia's front instead. "
        "It was cheaper, and it looked good. The sisters have been swapping clothes ever since.",
        "A Silvia wants to slide, but sliding is slow. Keep it straight on the way out."),
    "club_z": (
        "In Japan the Z is called Fairlady, and they say the name came from the musical My Fair Lady. Abroad it "
        "became simply the Z, the sports car that ordinary people could afford. It has kept its long nose ever since.",
        "Classic or modern, a Z car needs a gentle right foot out of the corners."),
    "evolution_meeting": (
        "To go rallying, Mitsubishi had to sell its rally car to the public. So it did, and then improved it, again "
        "and again, up to number ten. Where else could you buy four doors, a boot and a special stage winner?",
        "Use that traction. An Evo can put its power down earlier than anything else out there."),
    "stars_of_pleiades": (
        "Subaru is the Japanese name for the Pleiades, a cluster of stars, and you can see them on the badge. The big "
        "one stands for the parent company and the small ones for those that joined it. Now look for them in your "
        "mirrors.",
        "Mixed field, mixed strengths. The Imprezas launch hard and the BRZs turn in sharp, so drive to your car."),
    "copen_race": (
        "A tiny roadster with a folding metal roof, a turbo and the face of a friendly frog. Nobody can be angry in a "
        "Copen, although the first corner will test that.",
        "With identical cars, it's all about the driver. Find a line and make it yours."),
    "clio_trophy": (
        "Someone at Renault looked at the small Clio, took out the back seats and put a V6 there. I'd like to have "
        "been at that meeting. The others kept the engine in front, and they'll make you work for it.",
        "The V6 is a handful in fast corners. Respect it and it will reward you."),
    "megane_cup": (
        "Renault Sport had one hobby, and that was the front-wheel drive record at the Nürburgring. Each new Mégane "
        "went back for it, and each time the neighbours answered. It's a wonderful way to develop a hatchback.",
        "Turn in early and be patient with the throttle. A Mégane rewards a clean exit."),
    "alpine_cup": (
        "Jean Rédélé sold Renaults in Dieppe and liked to race them over the Alps, hence the name. In 1973 the little"
        " A110 won the first world rally championship for makers. Not bad for a car from a small garage.",
        "Both cars are tiny and light. Brake late, turn in sharp and let the car dance."),
    "club_m": (
        "The M stands for Motorsport, and the first M3 was built because BMW needed a road car to race in touring "
        "cars. It's had several different engines since then, but the job hasn't changed.",
        "Precision wins here. Hit your marks every lap and save something for the Ring."),
    "silver_arrow": (
        "They say a Mercedes was one kilo too heavy for its race in 1934, so the team scraped off the white paint. "
        "Bare metal shone through, and the Silver Arrows were born. Historians doubt it. I prefer the story.",
        "Big engines and rear-wheel drive. Brake early, then squeeze the throttle instead of stamping on it."),
    "tourist_trophy": (
        "The TT takes its name from the Tourist Trophy on the Isle of Man, one of the oldest races in the world. "
        "People called its round shape a design exercise. Then it went racing, and they had to find another joke.",
        "The quattro grip lets you get on the power early. Use it."),
    "gti_cup": (
        "The first Golf GTI was a side project by a few enthusiasts at Volkswagen, who planned to build about 5,000 "
        "of them. People wanted a few more than that. It still has a golf ball for a gear knob, and tartan seats.",
        "A GTI is about carrying speed. Keep it smooth and don't scrub the front tyres."),
    "vette": (
        "The Corvette began in 1953 as a pretty show car without much of an engine. A V8 fixed that. It took until "
        "the eighth generation to move the engine behind the driver, and people still argue about it at my counter.",
        "Old Vettes are big and loose, new ones are brutally quick. Whatever you bring, mind the rear."),
    "camaro_meeting": (
        "When reporters asked what a Camaro was, Chevrolet said it's a small, vicious animal that eats Mustangs. That "
        "was in 1966, and the two are still not on speaking terms.",
        "All that torque wants to spin the rear. Squeeze the throttle, never stab it."),
    "aston_carnival": (
        "Aston Martin has been out of money more often than it has been out of style. It won Le Mans in 1959, and a "
        "certain film agent did the rest. These cars should be driven fast, but never in a hurry.",
        "These are heavy cars with big engines. Plan your braking and let the power do the rest."),
    "cobra_cup": (
        "Carroll Shelby was a chicken farmer who had won Le Mans. He took a light British roadster, put an American "
        "V8 in it and frightened everybody, including his customers. The Daytona Coupe then took the fight to "
        "Ferrari.",
        "A Cobra will bite if you rush it. Be gentle with the throttle and it is magic."),
    "ferrari_vs_lamborghini": (
        "They say Ferruccio Lamborghini, a tractor maker, complained to Enzo Ferrari and was told to stick to "
        "tractors. So he built a sports car instead. The factories are half an hour apart, and it's still not "
        "forgotten.",
        "This rivalry is older than most of the drivers out there. Respect the power, and finish it on the "
        "Nordschleife."),
    "gta_cup": (
        "GTA, with an A for alleggerita, which means lightened. In 1965 Alfa took a pretty family coupe, replaced the steel "
        "panels with aluminium ones, and won touring car races for years. I still have the poster.",
        "Small Alfas like to be kept moving. Brake late, turn in early and let the engine sing."),
    "mini_meeting": (
        "Alec Issigonis turned the engine sideways to make room for four people, and by accident made a racing car. It won "
        "the Monte Carlo Rally three times. The modern one is bigger, but it still corners like a dog chasing a ball.",
        "Keep your speed up through the corners. A Mini makes its time where the big cars lose it."),
    "beetle_cup": (
        "More than twenty-one million of these were built, and the shape hardly changed. My uncle had one. In winter the "
        "heater worked only when it wanted to, but the car always started.",
        "The engine hangs behind the rear wheels. Don't lift in the middle of a corner, and use every slipstream."),
    "2cv_classics": (
        "They asked for a car that could cross a ploughed field with a basket of eggs and not break one. Two cylinders, "
        "canvas roof, soft springs. Nobody asked for a racing car, so naturally somebody raced it.",
        "It leans like a sailing boat, but it won't fall over. Never lift, never brake if you can help it."),
    "en_grandvalley300": (
        "Grand Valley has been around since the very first Gran Turismo, and so has the habit of racing 300 kilometres on "
        "it. Sixty laps is long enough to forget what you had for breakfast.",
        "Sixty laps, and your tyres won't last twenty of them. Plan your stops before the start, not after."),
    "en_laguna200": (
        "The Corkscrew drops about as far as a five-storey building, and you can't see where it goes until you're "
        "already in it. Today you will do that ninety times.",
        "Be gentle on the brakes at the Corkscrew. The driver with tyres left at the end usually wins this one."),
    "en_roadster4h": (
        "Every year since 1989 Japan's car journalists have met at Tsukuba for four hours in Roadsters. They write about "
        "other people's driving for a living, so nobody lets them forget the result.",
        "All the cars are alike, so save fuel and tyres and stay out of trouble. One stop fewer beats a fast lap."),
    "en_r246_300": (
        "Nobody closes Route 246 for us any more, so we borrowed Monza. It was built in 110 days in 1922, and they've "
        "been going flat out there ever since. Same 300 kilometres, better espresso.",
        "Long straights, big stops. Look after the brakes and use the slipstream to save a little fuel."),
    "en_ssw150": (
        "The banking at Daytona is 31 degrees. Try to walk up it and you'll need your hands. At full speed it feels flat, "
        "and that's when drivers get careless.",
        "Smooth is fast on an oval. Hold your line, watch the traffic, and don't miss your pit entry."),
    "en_nur24h": (
        "They've raced here around the clock since 1970: the Nordschleife and the Grand Prix track in one lap of 25 "
        "kilometres. In one lap you can have sunshine, fog and somebody's barbecue smoke.",
        "A whole day and night, and the dark comes sooner than you think. Learn the track before the sun goes down."),
    "en_nur4h": (
        "Jackie Stewart called it the Green Hell, and he won here in fog and rain by four minutes. The Ring does not "
        "forgive, and it does not remember who you are.",
        "With laps this long you must decide a whole lap early if you stop. When in doubt, stop."),
    "en_suzuka1000": (
        "The Suzuka 1000 kilometres began in 1966, and for years they held it in the August heat. Drivers came back to "
        "the pits looking like they'd been swimming.",
        "Nearly six hours at Suzuka. Take care of the left front tyre in the long corners and it will take care of you."),
    "en_motegi8h": (
        "Motegi was too far to go, so this one is at Interlagos, where Brazil has held its thousand-mile race since "
        "1956. You go round the wrong way, against the clock. Your neck will tell you tomorrow.",
        "Tuned cars drink fuel. Turn the power down a little in traffic and you may save a whole stop."),
    "en_tsukuba9h": (
        "Two kilometres a lap, and sixteen cars on it. By lunch you'll know every bump by its first name, and every "
        "driver by their rear bumper.",
        "There's traffic on every lap here. Choose where you pass, and never fight a car you are already lapping."),
    "en_sarthe24h_1": (
        "They've been doing this since 1923. I went once, to watch for an hour, and came home two days later. The chicanes "
        "on the long straight came in 1990, and the cars simply learned to brake later.",
        "Twice around the clock. Drive at a pace you can keep, and let the others have the accidents."),
    "en_sarthe24h_2": (
        "Before 1990 the Mulsanne straight had no chicanes. Six kilometres, foot down. In 1988 somebody went past the "
        "speed trap at 405 kilometres an hour, and the car did not finish. They were very happy anyway.",
        "Top speed is everything here, but so is stopping. After a minute at full speed your brakes are cold."),
    "en_fuji1000": (
        "Fuji's straight is a kilometre and a half long, with the mountain watching. In the 1980s the big prototypes "
        "came here every autumn, and the weather usually had plans of its own.",
        "One long straight and a slow last sector. Get out of the final corner well and nobody will catch you."),
    "en_infineon": (
        "We're at Road Atlanta for this one. Since 1998 they've held a little Le Mans there every autumn, ten hours or "
        "a thousand miles. The Americans call it Petit, and then bring everything they have.",
        "Two hours and three quarters with fast and slow cars together. Lift for a moment in traffic if you must."),
    "en_capitan200": (
        "Mount Panorama is a public road. On other days people drive home on it, very slowly, because the police know "
        "all about us. The top of the mountain has walls where other tracks have grass.",
        "Be patient over the mountain and brave down the straight. One touch of the wall undoes an hour of work."),
    "en_newyork200": (
        "In 1948 they raced through the streets of Watkins Glen, and at one point the cars had to cross a railway line. "
        "They stopped the trains for it. Today there's a proper circuit, and the trains are on time.",
        "Fast corners and very little run-off. Keep some tyre for the last stint, that's where this race is decided."),
}

# Luca's farewell between the GT World Championship's prizes and the ending movie
ENDING_LINE = (
    "So that's the GT World Championship. I've poured a lot of coffee for people who said they'd win it. You're the "
    "one who did. Sit down for a moment, I'd like to show you something."
)
