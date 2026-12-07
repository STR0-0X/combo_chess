"""Tutorial lessons - rigged boards with one forced move each."""

from engine import *

LESSONS = [
    dict(
        name="The Pawn",
        text=("A pawn that captures leaves a MINE on the square it came "
              "from.\n\n"
              "Mines are not lethal. They stop a rook, bishop or queen dead "
              "on the square, and pin whatever lands on one for a turn. Take "
              "the knight on e5 and watch the square behind you."),
        board={'e1': 'wK', 'a8': 'bK', 'd4': 'wP', 'e5': 'bN', 'h8': 'bR'},
        allow=[('d4', 'e5')],
        goal=lambda g: len(g.mines) >= 1,
        done=("The mine sits on d4. Nothing slides through it now - a rook "
              "or queen coming down that file stops on top of it - and it is "
              "just as dangerous to you as to them.\n\n"
              "Three per side, and none can ever be laid inside a Fortress "
              "Zone - a king detonates any mine he walks up to, harmlessly.")),

    dict(
        name="The Knight",
        text=("After a capture the knight does one of two things: kill again, "
              "or leap away to safety.\n\n"
              "Take the pawn on e5. That black rook is watching the square you "
              "land on, so when the green options appear, jump to c4."),
        board={'e1': 'wK', 'a8': 'bK', 'd3': 'wN', 'e5': 'bP', 'e8': 'bR'},
        allow=[('d3', 'e5'), ('e5', 'c4')],
        goal=lambda g: g.score['w']['kills'] >= 1 and g.turn == 'b',
        done=("Kill, then vanish. The knight is the only piece that can end "
              "its turn somewhere safe.")),

    dict(
        name="The Bishop",
        text=("The bishop is artillery. He cannot touch the black pawn right "
              "next to him on b2 - try it, there is no red square there.\n\n"
              "But reach out three squares and he lands on his victim and "
              "detonates. Take f4."),
        board={'e1': 'wK', 'a8': 'bK', 'c1': 'wB', 'b2': 'bP',
               'f4': 'bP', 'g5': 'bR', 'e5': 'bN', 'g3': 'bP'},
        allow=[('c1', 'f4')],
        goal=lambda g: g.score['w']['kills'] >= 4,
        done=("Four pieces from one capture - the victim plus the three "
              "diagonal tiles ahead of where he landed.\n\n"
              "And he is now deep in enemy ground and cannot defend himself. "
              "That is what the blast costs.")),

    dict(
        name="The Rook",
        text=("The rook lands on what it kills, and the beam carries on "
              "through one more body behind it. Empty squares cost it "
              "nothing.\n\n"
              "Hover a3 first - the dashed orange square is the second piece "
              "that dies. Then take it."),
        board={'e1': 'wK', 'h8': 'bK', 'a1': 'wR',
               'a3': 'bP', 'a4': 'bN', 'a7': 'bR'},
        allow=[('a1', 'a3')],
        goal=lambda g: g.score['w']['kills'] >= 2,
        done=("Two for one. The rook on a7 survived because the beam only "
              "pierces one body.")),

    dict(
        name="Friendly Fire",
        text=("A body is a body - your own pieces block the beam too. So you "
              "are allowed to shoot one, marked with a purple X.\n\n"
              "Your pawn on a3 is in front of the black queen. Shoot through "
              "it."),
        board={'e1': 'wK', 'h8': 'bK', 'a1': 'wR', 'a3': 'wP', 'a4': 'bQ'},
        allow=[('a1', 'a3')],
        goal=lambda g: g.score['w']['value'] >= 4,
        done=("A pawn for a queen. Killing your own costs 2 Command Points "
              "and your bank is now negative - you cannot spend a thing until "
              "it climbs back above zero.")),

    dict(
        name="The Fortress Zone",
        text=("Every king projects the blue 3x3 dome around him. Nothing may "
              "ENTER it - beams stop at the wall, blasts are spared, combo "
              "chains cannot step across.\n\n"
              "Take the pawn on d5 and watch the beam die at the perimeter."),
        board={'e1': 'wK', 'd7': 'bK', 'd1': 'wR', 'd5': 'bP', 'd6': 'bN'},
        allow=[('d1', 'd5')],
        goal=lambda g: g.score['w']['kills'] >= 1 and g.turn == 'b',
        done=("The knight on d6 lived - it was inside the wall.\n\n"
              "An ordinary capture still walks straight in, though. Guards "
              "can be picked off, just one per turn.")),

    dict(
        name="Reinforcements",
        text=("Kills bank Command Points - one each, two for the queen's. "
              "Spend them to bring a DEAD piece back onto your first two "
              "ranks. It is free: you still get your move.\n\n"
              "You have 6 CP and a fallen queen. Drag her from the tray on "
              "the right onto d1."),
        board={'e1': 'wK', 'a8': 'bK', 'a1': 'wR', 'h1': 'wR',
               'b8': 'bN', 'g8': 'bB', 'a7': 'bP', 'b7': 'bP', 'g7': 'bP'},
        setup=lambda g: (g.cp.__setitem__('w', 6), g.dead['w'].append('Q'),
                         g.cp.__setitem__('b', 6), g.dead['b'].append('R')),
        allow=[],
        goal=lambda g: any(g.board[r][c] and g.board[r][c][:2] == 'wQ'
                           for r in range(8) for c in range(8)),
        done=("She carries a yellow dot now. Each piece comes back ONCE - "
              "when a revived piece dies again, it is gone for good.")),

    dict(
        name="The Snail",
        text=("If a game drags on, two snails arrive and crawl one square "
              "every second half-move, straight at the king they hunt. "
              "Nothing captures them. Nothing blocks them. The dome does not "
              "stop them.\n\n"
              "Your pawn on c4 will buy you exactly one crawl. Move your king "
              "to f4 and start running."),
        board={'e4': 'wK', 'a8': 'bK', 'b4': 'sw', 'c4': 'wP', 'h1': 'wR',
               'b8': 'bN', 'h8': 'bR', 'a7': 'bP', 'b7': 'bP'},
        setup=lambda g: (setattr(g, 'snails_out', True),
                         setattr(g, 'snail_clock', 1)),
        allow=[('e4', 'f4')],
        goal=lambda g: 'P' in g.dead['w'],      # the snail ate the pawn
        done=("It eats the pawn, then keeps coming. A snail moves at exactly "
              "the speed of a running king, so fleeing holds it off but never "
              "shakes it off - and the board has corners.\n\n"
              "Try it yourself now: throw the rook in its path and watch it "
              "get eaten, try to capture the snail, run the king into a "
              "corner. Nothing works. That is the point.")),
]
