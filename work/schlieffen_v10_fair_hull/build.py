from apertures import Deck, liner, shell_openings
from edit import Edit
from inspect_inputs import source
from loft import Shape, shell
from stern import Stern


def main():
    edit = Edit()
    edit.end_selection()
    edit.merge_middle()
    edit.plan["openings"] = []
    edit.plan["end_profiles"] = {}
    data = source()
    for end in (Shape(edit, True, data).generate(), Stern(edit, data)):
        outline = shell(edit, end) if end.bow else end.body(edit)
        openings = shell_openings(edit, end, outline)
        deck = Deck(end)
        for opening, exit in zip(openings, deck.build(edit, openings)):
            edit.plan["openings"].append(liner(edit, opening, exit))
        edit.plan["end_profiles"][end.role] = {
            "splice_z_m": end.join, "course_y_m": end.level.tolist(),
            "guide_rings": end.rows.tolist(), "deck_rail": end.sole().tolist(),
            "deck_interface": [deck.inner(z).tolist() for z in deck.nodes]}
    edit.write()


if __name__ == "__main__":
    main()
