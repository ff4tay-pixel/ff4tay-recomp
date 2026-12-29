"""The bosses of the five ways of the Challenge Dungeon of The Crystals: their numbers and what they do in battle.

Usage:  python -I tools/crystals_bosses.py ../recomp-tools/wii-recomp/recomp/runtime/crystals_bosses.h

runtime/crystals_dungeon.c adds them to the game's enemies, from number 577 on. Their pictures aren't here: tools/boss_pictures.py cuts
them from the player's own. Without them, a boss has the picture of an enemy of the game.
A script (btl/eth.bin) is a list; the format is in docs/enemy_scripts.md of ff4tay-disassembly. An instruction is bytes, a string is a
place to jump to, and is_at, under and hit do what's inside them only if it's true. The spells and how strong they're cast stay within
what the last bosses of the Depths do. After Maelstrom, which leaves everyone almost dead, there is never a blow to all the party.
"""
import struct
import sys

TURN, STAGE, SPEED, MAGIC, SPIRIT, HP, HP_PERCENT, CHANCE = 0, 1, 0xc, 0xe, 0xf, 0x10, 0x13, 0x21
CONFUSE, PROTECT, SHELL, SLOW, HASTE, HOLY, CURAJA, CURAGA = 3, 5, 6, 7, 8, 11, 17, 16
WHITE = (CONFUSE, PROTECT, SHELL, SLOW, HASTE, HOLY, CURAJA, CURAGA)  # White magic is cast with Spirit, the rest with Intellect.
FIRAGA, BLIZZAGA, THUNDAGA, BIO, TORNADO, QUAKE, DEATH, METEOR, FLARE, COMET = 31, 34, 37, 38, 39, 40, 43, 47, 48, 64
# LASER does 5 % of the caster's own HP for each hit and ignores defense, and Thunderbolt half: from the Cloud of Darkness both do
# 9999, and the user wants it so. Drain has so little power (20 for each hit) that magic defense stops it all: it isn't used.
DOOM, MIND_BLAST, BAD_BREATH, FALL, BLACK_HOLE, MAELSTROM, CRUSH = 106, 109, 111, 123, 125, 128, 139
THUNDERBOLT, LASER, EARTHQUAKE, THERMAL_RAYS, HELLFIRE, DIAMOND_DUST, TIDAL_WAVE = 152, 159, 161, 163, 242, 248, 270
ATTACK = 0x800
ONE, PARTY, ENEMIES, SELF, CHOSEN = 0, 0x10, 0x11, 0x20, 0x22
PHYSICAL, MAGICAL, ANY_HIT, FALLS, KEEPS_TURN = 0x40, 0x41, 0x60, 0x66, 0x69
FIRE, ICE, LIGHTNING, HOLY_ELEMENT, WIND, ABSORBS = 1, 2, 4, 0x10, 0x20, 0x40  # As in the records. Wind is also that of arrows and what's thrown.
# Common: not a boss for the game, but safe from every status. What a part of the statue isn't safe from, as bosses are from all of it (crystals_dungeon_open). Stop isn't a status: it has a bit no status uses.
POISON, BLIND, SILENCE, PETRIFY, KO, BERSERK, STOP = 1, 2, 4, 0x340, 0x80, 0x400, 0x10000
ELIXIR, MEGALIXIR, RAGNAROK, MURASAME, WYVERN_LANCE, FUMA_SHURIKEN = 211, 322, 63, 47, 39, 65
DRAGON, DEMON = 1, 4
ALL_ELEMENTS = 0x3f
FIRST_ENEMY = 577


def word(v): return struct.pack('<H', v & 0xffff)
def put(variable, value): return bytes([0x20, variable]) + word(value)
def clear(flag): return bytes([0x22, flag])
def on(flag): return bytes([0x23, flag])
def flash(): return bytes([0xe0, 0x10, 12, 1, 3, 0])  # As in a battle of the game.


LANGUAGES = ('english', 'french', 'spanish', 'portuguese')  # As WORDS_ in the engine's mods.h.
# What they're called and what they say, in the other three. The texts of the ways that lead to them are in mods/<language>/dialogue.txt.
TRANSLATED = {
    'Chaos': ('Chaos', 'Caos', 'Caos'),
    'The Emperor': ("L'Empereur", 'El Emperador', 'O Imperador'),
    'Cloud of Darkness': ('Nuage des Ténèbres', 'Nube Oscura', 'Nuvem das Trevas'),
    'Dark Tentacle': ('Tentacule sombre', 'Tentáculo oscuro', 'Tentáculo sombrio'),
    'Void Tentacle': ('Tentacule du néant', 'Tentáculo del vacío', 'Tentáculo do vazio'),
    'Neo Exdeath': ('Neo Exdeath',) * 3,
    'Long Arm': ('Bras long', 'Brazo largo', 'Braço longo'),
    'Short Arm': ('Bras court', 'Brazo corto', 'Braço curto'),
    'Visage': ('Visage', 'Rostro', 'Rosto'),
    'Tiger': ('Tigre',) * 3,
    'Magic': ('Magie', 'Magia', 'Magia'),
    'Machine': ('Machine', 'Máquina', 'Máquina'),
    'Power': ('Force', 'Fuerza', 'Força'),
    'Rest': ('Repos', 'Reposo', 'Repouso'),
    'Lady': ('Dame', 'Dama', 'Dama'),
    'Kefka': ('Kefka',) * 3,
    'Chaos: The circle of time closes on you!': ('Chaos : Le cercle du temps se referme !', 'Caos: ¡El círculo del tiempo se cierra!', 'Caos: O círculo do tempo se fecha!'),
    'Chaos: Two thousand years feed this rage!': ('Chaos : Deux mille ans nourrissent ma rage !', 'Caos: ¡Dos mil años alimentan esta ira!', 'Caos: Dois mil anos alimentam esta fúria!'),
    'Chaos: The circle... is broken...': ('Chaos : Le cercle... est brisé...', 'Caos: El círculo... se ha roto...', 'Caos: O círculo... se quebrou...'),
    'Emperor: Kneel! Heaven and Hell are mine.': ("Empereur : À genoux ! Le Ciel est à moi.", 'Emperador: ¡De rodillas! Cielo e infierno: míos.', 'Imperador: De joelhos! Céu e inferno: meus.'),
    'Emperor: Insects! I conquered death itself!': ("Empereur : Insectes ! J'ai vaincu la mort !", 'Emperador: ¡Insectos! ¡Yo vencí a la muerte!', 'Imperador: Insetos! Eu venci a própria morte!'),
    'Emperor: Impossible... I am the Emperor...': ("Empereur : Impossible... Je suis l'Empereur...", 'Emperador: Imposible... Soy el Emperador...', 'Imperador: Impossível... Eu sou o Imperador...'),
    'Cloud: We shall return all to the void.': ('Nuage : Nous rendrons tout au néant.', 'Nube: Devolveremos todo al vacío.', 'Nuvem: Devolveremos tudo ao vazio.'),
    'Cloud: The light resists. We shall devour it.': ('Nuage : La lumière résiste. Dévorons-la.', 'Nube: La luz resiste. La devoraremos.', 'Nuvem: A luz resiste. Vamos devorá-la.'),
    'Cloud: Light... within the darkness...': ('Nuage : Une lumière... dans les ténèbres...', 'Nube: Luz... en la oscuridad...', 'Nuvem: Luz... dentro das trevas...'),
    'Neo Exdeath: All memory and matter must go!': ('Neo Exdeath : Que toute matière disparaisse !', 'Neo Exdeath: ¡Memoria y materia, fuera!', 'Neo Exdeath: Memória e matéria, sumam!'),
    'Neo Exdeath: Then... I too... return...': ('Neo Exdeath : Moi aussi... je retourne...', 'Neo Exdeath: Entonces... yo también... vuelvo...', 'Neo Exdeath: Então... eu também... retorno...'),
    'The foot of the statue crumbles...': ("Le pied de la statue s'effrite...", 'El pie de la estatua se desmorona...', 'O pé da estátua desmorona...'),
    'Its middle breaks apart...': ('Le milieu se brise...', 'La parte central se rompe...', 'A parte do meio se parte...'),
    'The statue is no more... and someone laughs.': ("La statue n'est plus... et quelqu'un rit.", 'La estatua ya no existe... y alguien se ríe.', 'A estátua não existe mais... e alguém ri.'),
    'Kefka: Hope? Dreams? How dreadfully dull!': ('Kefka : Espoir ? Rêves ? Quel ennui mortel !', 'Kefka: ¿Esperanza? ¿Sueños? ¡Qué tedio!', 'Kefka: Esperança? Sonhos? Que tédio mortal!'),
    'Kefka: I will smash it all to smithereens!': ('Kefka : Je vais tout réduire en miettes !', 'Kefka: ¡Lo haré todo añicos!', 'Kefka: Vou deixar tudo em pedacinhos!'),
    'Kefka: No fun... it was no fun at all...': ("Kefka : Pas drôle... ce n'était pas drôle...", 'Kefka: Qué poco... qué poco divertido...', 'Kefka: Sem graça... não teve graça nenhuma...'),
}


def in_language(text, language): return text if not language else TRANSLATED[text][language - 1]


class Says:
    def __init__(self, text): self.text = text

    def line(self, language):
        text = in_language(self.text, language).encode('cp1252')  # The game's letters.
        assert len(text) <= 48, text
        return bytes([0x61, len(text)]) + text + b'\x90\x05'  # The banner, and it goes.


def says(text): return Says(text)


def cast(spell, target, magic=None):
    return (b'' if magic is None else put(SPIRIT if spell in WHITE else MAGIC, magic)) + bytes([0x26, target]) + b'\x10' + word(spell)


def back(spell, magic): return put(SPIRIT if spell in WHITE else MAGIC, magic) + b'\x27' + word(0x800) + cast(spell, CHOSEN)  # To whoever did it.


HIT_ONE = cast(ATTACK, ONE)
def unit(n): return b'\x27' + word(FIRST_ENEMY + n)  # What the next instruction is about.


GETS_UP, WAIT = b'\x90\x03', b'\x80\x0a'
END, AGAIN = b'\x41', b'\x42'  # AGAIN: the turns start from 1.


class Jump:
    def __init__(self, to): self.to = to


class When:
    def __init__(self, opcode, rest, inside): self.opcode, self.rest, self.inside = opcode, rest, inside


def is_at(variable, value, *inside): return When(0x33, bytes([variable]) + word(value), inside)
def under(variable, value, *inside): return When(0x34, bytes([variable]) + word(value), inside)
def hit(flag, *inside): return When(0x31, bytes([flag]), inside)  # And it's forgotten.
def maybe(percent, *inside): return under(CHANCE, percent, *inside)


def turns(*each):
    """What it does in each turn, and then again from the first."""
    out = []
    for i, lines in enumerate(each):
        last = i == len(each) - 1
        out += [*lines, AGAIN] if last else [is_at(TURN, i + 1, *lines, END)]
    return out


def boss(starts, breaks, falls, first, second, answers, at=50, changes=(), with_others=False, takes_all=False, alone=(), tier=None, then=()):
    """It speaks, does the first turns and, under some of its HP, the second ones. Answers: what it does as it's hit.
    Alone: what it does before its turns once no other is left. With others: only the last of them to fall has last words. Takes all: the others fall with it, as with some bosses of the game (462, 564).
Tier: what is said as the last of those together falls, and who they are. Then: who comes next, those in reserve (WAITING) and the ones who
    take the place of another (COMES). They get up before the last one falls, or the battle would be won; 463 does it so."""
    says_last = [says(falls)] if falls else []
    if with_others:
        says_last = [When(0x32, b'\0', says_last)]
    if tier:
        next_ones = [WAIT]  # With all their HP.
        for n in reversed(then):
            next_ones = [unit(n) + GETS_UP, unit(n) + clear(FALLS), *next_ones]
        next_ones = [flash(), says(tier[0]), *next_ones]
        for n in tier[1]:  # The others have no HP left, even if they haven't fallen yet: one blow may take some.
            next_ones = [unit(n), under(HP, 1, *next_ones)]
        says_last = [unit(then[0]), When(0x32, b'\2', next_ones)]  # And no one has called them.
    if alone:
        first, second = ([When(0x32, b'\0', alone), *each] for each in (first, second))
    main = [is_at(STAGE, 0, put(STAGE, 1), clear(FALLS), *([says(starts)] if starts else [])),
            under(HP, 1, Jump('falls')),
            is_at(STAGE, 1, under(HP_PERCENT, at, Jump('breaks')), *first),
            *second]
    reaction = [on(KEEPS_TURN),
                is_at(STAGE, 0, clear(FALLS)),  # Hit before its first turn.
                under(HP, 1, 'falls', *says_last, on(FALLS), cast(FALL, ENEMIES if takes_all else SELF), END),
                under(STAGE, 2, under(HP_PERCENT, at, 'breaks', put(STAGE, 2), put(TURN, 0), clear(ANY_HIT),
                                      *([flash(), says(breaks)] if breaks else []), *changes, END)),
                *answers, END]
    return assemble(main, reaction)


def companion(of, each, answers):
    """It falls in its turn if another has, as some of the game's do (352 and 336, of the four fiends of Part 1): in case it didn't with it."""
    return assemble([unit(of), When(0x32, b'\2', [cast(FALL, SELF), END]), *each], [on(KEEPS_TURN), *answers, END])


def assemble(main, reaction):
    """The script in each of LANGUAGES."""
    return [assemble_in(language, main, reaction) for language in range(len(LANGUAGES))]


def assemble_in(language, main, reaction):
    out, places, jumps = bytearray(2), {}, []

    def add(lines):
        for line in lines:
            if isinstance(line, str):
                assert line not in places
                places[line] = len(out)
            elif isinstance(line, Jump):
                out.append(0x40)
                jumps.append((len(out), line.to))
                out.extend(b'\0\0')
            elif isinstance(line, When):
                out.append(line.opcode)
                at = len(out)
                out.extend(b'\0\0' + line.rest)
                add(line.inside)
                out[at:at + 2] = word(len(out) - at)
            elif isinstance(line, Says):
                out.extend(line.line(language))
            else:
                out.extend(line)
    add(main)
    out[0:2] = word(len(out))
    add(reaction)
    for at, to in jumps:
        out[at:at + 2] = struct.pack('<h', places[to] - at)
    return bytes(out)


# Key: the name of the file of its picture. Stand in: the picture of the game it has without one (Beelzebul, Astaroth, Echidna,
# Tiamat, Atmos, Iron Giant, King Behemoth, Ahriman), and its size. The numbers: Omega has 165000 HP and 16 hits of 255, Lord Dragon 180000 and 14, Ultima Weapon 230000 and 15.
CLOUD, LONG_ARM, SHORT_ARM, VISAGE, TIGER, MAGIC_GOD, MACHINE, POWER, REST, LADY, KEFKA = 2, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18  # Their places in the list.
NEO_LAST_WORDS = 'Neo Exdeath: Then... I too... return...'
NEO_ALONE = [maybe(35, cast(METEOR, PARTY, 25), END)]
def of_tier(line, them, then):
    """For boss, by who it is."""
    return lambda me: dict(tier=(line, [n for n in them if n != me]), then=then)


FOOT = of_tier('The foot of the statue crumbles...', [LONG_ARM, SHORT_ARM, VISAGE], [TIGER, MAGIC_GOD, MACHINE, POWER])
MIDDLE = of_tier('Its middle breaks apart...', [TIGER, MAGIC_GOD, MACHINE, POWER], [REST, LADY])
TOP = of_tier('The statue is no more... and someone laughs.', [REST, LADY], [KEFKA])
BOSSES = [
    dict(key='chaos', name='Chaos', stand_in=(164, 80, 80), hp=200000, hits=14, attack=230, defense=12, magic_defense=130, speed=(52, 57), magic=45,
         race=DEMON, resists=ABSORBS | FIRE, weak=0,
         script=boss('Chaos: The circle of time closes on you!', 'Chaos: Two thousand years feed this rage!', 'Chaos: The circle... is broken...',
                     turns([cast(HELLFIRE, PARTY, 60)],
                           [HIT_ONE, maybe(40, HIT_ONE)],
                           [maybe(50, cast(TIDAL_WAVE, PARTY, 60), END), cast(QUAKE, PARTY, 50)],
                           [cast(FLARE, ONE, 45)]),
                     turns([cast(TIDAL_WAVE, PARTY, 80)],
                           [HIT_ONE, HIT_ONE],
                           [maybe(50, cast(FLARE, ONE, 55), END), cast(TORNADO, ONE, 100)],
                           [cast(METEOR, PARTY, 25)],
                           [cast(FLARE, ONE, 45), HIT_ONE]),
                     [hit(PHYSICAL, maybe(25, HIT_ONE, END)), hit(MAGICAL, maybe(30, back(FIRAGA, 45), END))],
                     changes=[cast(CURAJA, SELF, 60), cast(HASTE, SELF)])),
    dict(key='emperor', name='The Emperor', stand_in=(163, 78, 78), hp=150000, hits=13, attack=215, defense=14, magic_defense=150, speed=(50, 55), magic=50,
         race=0, resists=0, weak=0,
         script=boss('Emperor: Kneel! Heaven and Hell are mine.', 'Emperor: Insects! I conquered death itself!', 'Emperor: Impossible... I am the Emperor...',
                     turns([cast(PROTECT, SELF), cast(SHELL, SELF)],
                           [maybe(50, cast(CONFUSE, PARTY, 35), END), cast(SLOW, PARTY, 50)],
                           [HIT_ONE],
                           [cast(THUNDAGA, PARTY, 50)],
                           [cast(BIO, ONE, 55)],
                           [cast(COMET, PARTY, 200)]),
                     turns([cast(COMET, PARTY, 230)],  # His Starfall.
                           [cast(BIO, ONE, 60), HIT_ONE],
                           [maybe(50, cast(DEATH, ONE, 60), END), cast(FLARE, ONE, 50)],
                           [maybe(50, cast(CONFUSE, PARTY, 40), END), cast(BLIZZAGA, PARTY, 60)],
                           [cast(HOLY, ONE, 45)],
                           [cast(METEOR, PARTY, 28)]),
                     [hit(MAGICAL, maybe(35, back(THUNDAGA, 45), END)), hit(PHYSICAL, maybe(20, cast(BIO, ONE, 45), END))])),
    dict(key='cloud_of_darkness', name='Cloud of Darkness', stand_in=(169, 50, 101), hp=120000, hits=12, attack=205, defense=10, magic_defense=160, speed=(48, 53), magic=60,
         race=0, resists=0, weak=HOLY_ELEMENT,
         script=boss('Cloud: We shall return all to the void.', 'Cloud: The light resists. We shall devour it.', 'Cloud: Light... within the darkness...',
                     turns([cast(THERMAL_RAYS, PARTY, 60)],
                           [HIT_ONE],
                           [cast(LASER, ONE, 60)],
                           [maybe(50, cast(BAD_BREATH, ONE, 50), END), cast(BIO, ONE, 60)],
                           [cast(THUNDERBOLT, ONE, 80)]),
                     turns([cast(BLACK_HOLE, PARTY)],
                           [cast(THERMAL_RAYS, PARTY, 90)],
                           [cast(LASER, ONE, 60), HIT_ONE],
                           [cast(THERMAL_RAYS, PARTY, 80)],
                           [cast(FLARE, ONE, 50)]),
                     [hit(MAGICAL, maybe(30, back(LASER, 50), END))], takes_all=True)),
    dict(key='tentacle_1', name='Dark Tentacle', stand_in=(162, 103, 94), hp=66666, hits=9, attack=150, defense=4, magic_defense=250, speed=(44, 49), magic=40,
         race=0, resists=0, weak=0, exp=20000, floats=1,
         script=companion(CLOUD, turns([HIT_ONE], [cast(BIO, ONE, 40)], [maybe(50, cast(SLOW, ONE, 50), END), HIT_ONE], [cast(BLIZZAGA, ONE, 35)]),
                          [hit(PHYSICAL, maybe(25, HIT_ONE, END))])),
    dict(key='tentacle_2', name='Void Tentacle', stand_in=(162, 103, 94), hp=66666, hits=9, attack=150, defense=200, magic_defense=30, speed=(42, 47), magic=40,
         race=0, resists=0, weak=ALL_ELEMENTS, exp=20000, floats=1,
         script=companion(CLOUD, turns([maybe(50, cast(CONFUSE, ONE, 45), END), HIT_ONE], [HIT_ONE], [cast(THUNDAGA, ONE, 45)], [cast(DEATH, ONE, 40)]),
                          [hit(MAGICAL, maybe(25, back(BIO, 35), END))])),
    # Neo Exdeath is four: the demon above (Top), the heart (Middle), the beasts at the left (Back) and the claws below (Front). None of them uses Maelstrom, as the others act too.
    dict(key='neo_exdeath_1', level=67, steal=WYVERN_LANCE, name='Neo Exdeath', stand_in=(174, 80, 115), hp=55000, hits=11, attack=180, defense=10, magic_defense=140, speed=(48, 53), magic=40,
         race=DRAGON, resists=0, weak=0, exp=40000,
         script=boss('Neo Exdeath: All memory and matter must go!', None, NEO_LAST_WORDS,
                     turns([cast(FLARE, ONE, 38)], [HIT_ONE], [cast(HOLY, ONE, 35)], [cast(METEOR, PARTY, 14)]),
                     turns([cast(METEOR, PARTY, 16)], [cast(FLARE, ONE, 42)], [cast(DOOM, ONE, 100)], [HIT_ONE]),
                     [hit(MAGICAL, maybe(20, back(HOLY, 30), END))], with_others=True, alone=NEO_ALONE)),
    dict(key='neo_exdeath_2', level=83, steal=FUMA_SHURIKEN, name='Neo Exdeath', stand_in=(174, 80, 115), hp=55000, hits=12, attack=190, defense=16, magic_defense=90, speed=(42, 47), magic=40,
         race=DEMON, resists=0, weak=0, exp=40000,
         script=boss(None, None, NEO_LAST_WORDS,
                     turns([HIT_ONE], [cast(CRUSH, ONE, 70)], [cast(EARTHQUAKE, PARTY, 30)]),
                     turns([HIT_ONE], [cast(CRUSH, ONE, 90)], [cast(EARTHQUAKE, PARTY, 35)]),
                     [hit(PHYSICAL, maybe(25, HIT_ONE, END))], with_others=True, alone=NEO_ALONE)),
    dict(key='neo_exdeath_3', common=1, level=86, steal=RAGNAROK, name='Neo Exdeath', stand_in=(174, 80, 115), hp=60000, hits=9, attack=160, defense=8, magic_defense=160, speed=(45, 50), magic=40,
         race=0, resists=0, weak=0, exp=40000,
         script=boss(None, None, NEO_LAST_WORDS,
                     turns([cast(BAD_BREATH, ONE, 40)], [cast(BLIZZAGA, PARTY, 35)], [HIT_ONE], [cast(BIO, ONE, 45)]),
                     turns([cast(THUNDAGA, PARTY, 40)], [maybe(50, cast(CONFUSE, ONE, 50), END), HIT_ONE], [cast(BIO, ONE, 50)], [cast(BAD_BREATH, ONE, 50)]),
                     [hit(MAGICAL, maybe(20, back(BIO, 35), END))], with_others=True, alone=NEO_ALONE)),
    dict(key='neo_exdeath_4', open_to=BLIND, level=81, steal=MURASAME, name='Neo Exdeath', stand_in=(174, 80, 115), hp=50000, hits=13, attack=200, defense=6, magic_defense=80, speed=(50, 55), magic=35,
         race=0, resists=0, weak=0, exp=40000,
         script=boss(None, None, NEO_LAST_WORDS,
                     turns([HIT_ONE], [cast(BIO, ONE, 40)], [HIT_ONE]),
                     turns([HIT_ONE], [HIT_ONE, maybe(40, HIT_ONE)], [cast(BIO, ONE, 50)]),
                     [hit(PHYSICAL, maybe(30, HIT_ONE, END))], with_others=True, alone=NEO_ALONE)),
    # The statue, from its foot to its top, and then Kefka: one battle. As the last of a tier falls the next comes. HP: 90000, 123000 and 49999 in all.
    dict(key='long_arm', level=73, name='Long Arm', stand_in=(165, 80, 80), hp=33000, hits=12, attack=180, defense=14, magic_defense=70, speed=(42, 47), magic=30,
         race=DEMON, resists=0, weak=WIND, exp=15000, open_to=BERSERK | KO | PETRIFY, steal=ELIXIR,
         script=boss(None, None, None,
                     turns([HIT_ONE], [HIT_ONE], [cast(QUAKE, PARTY, 35)]),
                     turns([HIT_ONE], [cast(CRUSH, ONE, 60)], [cast(QUAKE, PARTY, 40)]),
                     [hit(PHYSICAL, maybe(20, HIT_ONE, END))], **FOOT(LONG_ARM))),
    dict(key='short_arm', level=73, name='Short Arm', stand_in=(162, 103, 94), hp=27000, hits=11, attack=165, defense=20, magic_defense=50, speed=(47, 52), magic=30,
         race=DEMON, resists=0, weak=ICE, exp=10000, open_to=BERSERK | SILENCE, steal=ELIXIR,
         script=boss(None, None, None,
                     turns([cast(PROTECT, SELF)], [HIT_ONE], [HIT_ONE], [cast(BIO, ONE, 30)]),
                     turns([HIT_ONE], [cast(BIO, ONE, 40)]),
                     [hit(PHYSICAL, maybe(30, HIT_ONE, END))], **FOOT(SHORT_ARM))),
    dict(key='visage', level=74, name='Visage', stand_in=(166, 80, 80), hp=30000, hits=9, attack=150, defense=8, magic_defense=130, speed=(44, 49), magic=35,
         race=DEMON, resists=0, weak=FIRE, exp=15000, open_to=BLIND, steal=ELIXIR,
         script=boss(None, None, None,
                     turns([cast(SLOW, PARTY, 35)], [cast(FIRAGA, PARTY, 25)], [cast(BIO, ONE, 40)], [HIT_ONE]),
                     turns([cast(MIND_BLAST, ONE, 35)], [cast(FIRAGA, PARTY, 30)], [cast(BAD_BREATH, ONE, 40)]),
                     [hit(MAGICAL, maybe(20, back(BIO, 30), END))], **FOOT(VISAGE))),
    dict(key='tiger', level=70, name='Tiger', stand_in=(165, 80, 80), hp=30000, hits=12, attack=185, defense=8, magic_defense=70, speed=(50, 55), magic=35,
         race=0, resists=ABSORBS | FIRE, weak=ICE, exp=10000, open_to=POISON, steal=ELIXIR,
         script=boss(None, None, None,
                     turns([HIT_ONE], [cast(FIRAGA, ONE, 40)], [HIT_ONE], [cast(HELLFIRE, PARTY, 25)]),
                     turns([HIT_ONE], [cast(HELLFIRE, PARTY, 30)]),
                     [hit(PHYSICAL, maybe(20, HIT_ONE, END))], **MIDDLE(TIGER))),
    dict(key='magic', level=72, name='Magic', stand_in=(163, 78, 78), hp=41000, hits=7, attack=130, defense=6, magic_defense=170, speed=(46, 51), magic=40,
         race=0, resists=0, weak=0, exp=15000, open_to=SILENCE, steal=ELIXIR,
         script=boss(None, None, None,
                     turns([cast(SHELL, SELF)], [cast(BLIZZAGA, PARTY, 28)], [cast(THUNDAGA, PARTY, 28)], [cast(CONFUSE, ONE, 40)], [cast(FLARE, ONE, 30)]),
                     turns([cast(FLARE, ONE, 35)], [cast(BLIZZAGA, PARTY, 32)], [cast(THUNDAGA, PARTY, 32)]),
                     [hit(MAGICAL, maybe(30, back(THUNDAGA, 30), END))], **MIDDLE(MAGIC_GOD))),
    dict(key='machine', level=73, name='Machine', stand_in=(169, 50, 101), hp=24000, hits=9, attack=150, defense=40, magic_defense=40, speed=(40, 45), magic=35,
         race=0, resists=0, weak=LIGHTNING, exp=10000, open_to=STOP | KO, steal=ELIXIR,
         script=boss(None, None, None,
                     turns([cast(THUNDAGA, ONE, 30)], [HIT_ONE], [cast(THERMAL_RAYS, PARTY, 28)]),
                     turns([cast(THERMAL_RAYS, PARTY, 32)], [cast(LASER, ONE, 25)]),
                     [hit(MAGICAL, maybe(20, back(THUNDAGA, 25), END))], **MIDDLE(MACHINE))),
    dict(key='power', level=73, name='Power', stand_in=(162, 103, 94), hp=28000, hits=13, attack=195, defense=16, magic_defense=40, speed=(44, 49), magic=20,
         race=0, resists=0, weak=0, exp=15000, open_to=BERSERK | STOP, steal=ELIXIR,
         script=boss(None, None, None,
                     turns([HIT_ONE], [HIT_ONE], [HIT_ONE, HIT_ONE]),
                     turns([HIT_ONE, HIT_ONE], [cast(TORNADO, ONE, 60)], [HIT_ONE]),
                     [hit(PHYSICAL, maybe(30, HIT_ONE, END))], **MIDDLE(POWER))),
    dict(key='rest', level=71, name='Rest', stand_in=(166, 80, 80), hp=40000, hits=11, attack=180, defense=8, magic_defense=110, speed=(47, 52), magic=45,
         race=0, resists=0, weak=0, exp=25000, floats=1, steal=RAGNAROK,
         script=boss(None, None, None,
                     turns([cast(SLOW, PARTY, 40)], [HIT_ONE], [cast(METEOR, PARTY, 16)], [cast(DOOM, ONE, 100)], [cast(MIND_BLAST, ONE, 40)]),
                     turns([cast(METEOR, PARTY, 20)], [cast(FLARE, ONE, 40)], [HIT_ONE], [cast(DEATH, ONE, 40)]),
                     [hit(MAGICAL, maybe(25, back(FLARE, 25), END))], **TOP(REST))),
    # She heals him while he's there, and then herself.
    dict(key='lady', level=58, name='Lady', stand_in=(169, 50, 101), hp=9999, hits=7, attack=130, defense=10, magic_defense=160, speed=(50, 55), magic=45,
         race=0, resists=ABSORBS | ALL_ELEMENTS, weak=0, exp=15000, floats=1, steal=RAGNAROK,
         script=boss(None, None, None,
                     turns([cast(SHELL, SELF), cast(PROTECT, SELF)], [cast(HOLY, ONE, 35)], [cast(HOLY, ONE, 35)],
                           [unit(REST), When(0x37, b'\0', [put(SPIRIT, 40), unit(REST) + cast(CURAGA, CHOSEN), END]), cast(CURAGA, SELF, 40)]),
                     turns([cast(HOLY, ONE, 42)], [cast(CURAGA, SELF, 40)], [cast(HOLY, ONE, 42)], [cast(HOLY, ONE, 42)]),
                     [hit(MAGICAL, maybe(25, back(HOLY, 28), END))], **TOP(LADY))),
    dict(key='kefka', level=71, steal=MEGALIXIR, name='Kefka', stand_in=(170, 85, 77), hp=62000, hits=14, attack=240, defense=12, magic_defense=150, speed=(54, 59), magic=55,
         race=0, resists=0, weak=0, floats=1,
         script=boss('Kefka: Hope? Dreams? How dreadfully dull!', 'Kefka: I will smash it all to smithereens!', 'Kefka: No fun... it was no fun at all...',
                     turns([HIT_ONE],
                           [maybe(33, cast(FIRAGA, PARTY, 60), END), maybe(50, cast(BLIZZAGA, PARTY, 60), END), cast(THUNDAGA, PARTY, 60)],
                           [cast(MAELSTROM, PARTY)],
                           [HIT_ONE],
                           [cast(FLARE, ONE, 50)],
                           [cast(MIND_BLAST, ONE, 40)]),
                     turns([HIT_ONE, HIT_ONE],
                           [cast(DIAMOND_DUST, PARTY, 200)],
                           [cast(MAELSTROM, PARTY)],
                           [cast(HOLY, ONE, 45)],
                           [cast(METEOR, PARTY, 28)],
                           [cast(FLARE, ONE, 55), HIT_ONE]),
                     [hit(PHYSICAL, maybe(30, HIT_ONE, END)), hit(MAGICAL, maybe(30, back(FLARE, 30), END))], changes=[cast(HASTE, SELF)]))]
# The five ways, from left to right: the name asked for, and those in its battle. The ones waiting aren't there until another calls them.
WAYS = ['Chaos', 'The Emperor', 'Cloud of Darkness', 'Neo Exdeath', 'Kefka']
BATTLES = [['chaos'], ['emperor'], ['cloud_of_darkness', 'tentacle_1', 'tentacle_2'],
           ['neo_exdeath_1', 'neo_exdeath_2', 'neo_exdeath_3', 'neo_exdeath_4'], ['long_arm', 'short_arm', 'visage', 'tiger', 'magic', 'machine', 'power']]
WAITING = ['tiger', 'magic', 'machine', 'power']  # The last of their battle.
# There is only room for eight: the last three take the place of one who fell, two tiers before (crystals_dungeon_place). They're the last of the
# list, and each has the number of picture of one of the first three, as the game has only 16 free (184 - 199).
COMES = {'rest': 'long_arm', 'lady': 'short_arm', 'kefka': 'visage'}
LEVEL, EXP, GIL = 99, 150000, 50000  # Level and EXP: of those that don't say. The chance to steal depends on the level.
KEYS = [b['key'] for b in BOSSES]
assert [KEYS[n] for n in (CLOUD, LONG_ARM, SHORT_ARM, VISAGE, TIGER, MAGIC_GOD, MACHINE, POWER, REST, LADY, KEFKA)] == ['cloud_of_darkness', *BATTLES[-1], *COMES]
assert sorted([k for b in BATTLES for k in b] + [*COMES]) == sorted(KEYS) and KEYS[-3:] == [*COMES] and len(KEYS) <= 16 + len(COMES)

if __name__ == '__main__':
    out = '// The bosses of the Challenge Dungeon of The Crystals Part 3. Made by tools/crystals_bosses.py of ff4tay-recomp.\n'
    for b in BOSSES:
        for language, script in zip(LANGUAGES, b['script']):
            out += 'static const uint8_t %s_%s[] = {\n' % (b['key'], language)
            out += ',\n'.join('  ' + ', '.join(map(str, script[i:i + 32])) for i in range(0, len(script), 32)) + '};\n'
    out += 'enum { FIRST_ENEMY = %d, OPEN_TO_STOP = 0x%x };\n' % (FIRST_ENEMY, STOP)
    out += '''static const struct {
  const char *key, *name[%d];  // The names, and the scripts at the end, in each language, as WORDS_ in mods.h.
  int stand_in, width, height;  // The picture of the game it has without its own, and its size.
  uint32_t hp, exp, gil;
  int level, hits, attack, defense, magic_defense, slowest, fastest, magic, race, resists, weak, steal, floats, open_to, common;  // Common: without the bit of the bosses, and safe from every status. Steal: 0 = as the one it's copied from. Open to: statuses, and OPEN_TO_STOP.
  struct { const uint8_t *bytes; uint32_t size; } script[%d];
} bosses[] = {
''' % (len(LANGUAGES), len(LANGUAGES))
    for b in BOSSES:
        exp = b.get('exp', EXP)
        numbers = [*b['stand_in'], b['hp'], exp, exp * GIL // EXP, b.get('level', LEVEL), b['hits'], b['attack'], b['defense'], b['magic_defense'], *b['speed'], b['magic'], b['race'], b['resists'], b['weak'], b.get('steal', 0), b.get('floats', 0), b.get('open_to', 0), b.get('common', 0)]
        names = [''.join(chr(c) if c < 0x80 else '\\%03o' % c for c in in_language(b['name'], n).encode('cp1252')) for n in range(len(LANGUAGES))]
        out += '  {"%s", {%s}, %s, {%s}},\n' % (b['key'], ', '.join('"%s"' % n for n in names), ', '.join(map(str, numbers)),
                                               ', '.join('{%s_%s, sizeof %s_%s}' % (b['key'], n, b['key'], n) for n in LANGUAGES))
        print(b['key'], *map(len, b['script']), 'bytes')
    battles = [[[b['key'] for b in BOSSES].index(k) for k in one] for one in BATTLES]
    out += '};\nenum { MOST_TOGETHER = %d };\n' % max(map(len, battles))
    out += 'static const struct { int count, there, who[MOST_TOGETHER]; } boss_battles[] = {%s};  // There: the others wait.\n' % ', '.join(
        '{%d, %d, {%s}}' % (len(o), sum(BOSSES[n]['key'] not in WAITING for n in o), ', '.join(map(str, o))) for o in battles)
    out += 'enum { COMERS = %d };  // The last ones of the list, and whose place each takes.\nstatic const int place_of[COMERS] = {%s};\n' % (len(COMES), ', '.join(str(KEYS.index(k)) for k in COMES.values()))
    open(sys.argv[1], 'w', newline='\n').write(out)
