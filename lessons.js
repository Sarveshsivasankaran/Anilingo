/* Curated practice lines, not a transcription of the original film. */
const SOURCE='https://commons.wikimedia.org/wiki/File:Hiwa_Kouta_-_O_N%C4%93san_ni_Matta_Mimi-chan_(2019)_(without_audio_variant).webm';
const LESSONS=[
 {id:'morning',title:'A morning greeting',tag:'01 · GREETINGS',source:SOURCE,romaji:'Ohayō. Genki?',english:'Morning! How are you?',
  words:[['おはよう','ohayō','Good morning','A casual greeting. Say おはようございます to be more polite.'],'。',['元気','げんき · genki','Well; doing okay','With a rising tone, 元気？ is a casual “How are you?”'],'？']},
 {id:'thanks',title:'Here, this is for you',tag:'02 · EVERYDAY',source:SOURCE,romaji:'Kore, dōzo.',english:'Here you go.',
  words:[['これ','kore','This; this one','Use これ for something near the speaker.'],'、',['どうぞ','dōzo','Here you go; please go ahead','A polite expression when offering something or inviting someone to go first.'],'。']},
 {id:'together',title:'Let’s go together',tag:'03 · INVITATIONS',source:SOURCE,romaji:'Issho ni ikō.',english:'Let’s go together.',
  words:[['一緒','いっしょ · issho','Together','一緒に means “together” when it describes an action.'],['に','ni','Particle in 一緒に','Here it turns 一緒 into an expression describing how you go.'],['行こう','いこう · ikō','Let’s go','This is the casual volitional form of 行く (to go).'],'。']}
];
LESSONS.push(
 {id:'surprise',title:'What’s that?',collection:'The Tanuki Kid',romaji:'E, nani sore?',english:'Huh? What’s that?',
  words:[['えっ','e','Huh?; what?','A short reaction to something unexpected.'],'、',['何','なに · nani','What','Here it asks what the thing is.'],['それ','sore','That; that thing','Points to something near the listener or just mentioned.'],'？']},
 {id:'wait',title:'Wait a second',collection:'The Tanuki Kid',romaji:'Chotto matte!',english:'Wait a second!',
  words:[['ちょっと','chotto','A bit; a moment','Here it means “a moment” rather than a small amount.'],['待って','まって · matte','Wait','The て-form of 待つ. Used alone, it’s a casual request.'],'！']}
);
LESSONS.unshift({
 id:'kosys-greeting',title:'Good morning at work',collection:'KOSYS!',original:true,
 cues:[
  {at:0.46,romaji:'Ohayō…',english:'Morning…',words:[
   ['おはよう','ohayō','Good morning','The casual version. The next speaker uses the more polite おはようございます.'],'…']},
  {at:2.13,romaji:'A, kachō. Ohayō gozaimasu.',english:'Oh, boss. Good morning.',words:[
   ['あ','a','Oh','A little sound of recognition.'],'、',['課長','かちょう · kachō','Section manager','A workplace title you can use when addressing the person directly.'],'。',['おはようございます','ohayō gozaimasu','Good morning (polite)','The polite morning greeting for a boss, colleague, or someone you don’t know well.'],'。']},
  {at:5.97,romaji:'Sono…',english:'Um…',words:[
   ['その','sono','Um; well','Here the speaker trails off while deciding what to say.'],'…']},
  {at:7.21,romaji:'Kyū de warui n da kedo…',english:'Sorry to spring this on you, but…',words:[
   ['急で','きゅうで · kyū de','For the short notice','急 means sudden or abrupt; で links it to the apology.'],['悪い','わるい · warui','Sorry','Literally “bad,” but here it’s the speaker acknowledging the inconvenience.'],['んだけど','n da kedo','But…','A conversational lead-in to what follows. Ending here softens the setup.'],'…']}
 ]});
