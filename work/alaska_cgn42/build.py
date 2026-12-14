from model import Ship
from bow import bow_marks,anchors,vents
from rails import railings
from trim import trim


if __name__=='__main__':
    ship=Ship()
    bow_marks(ship);anchors(ship);vents(ship);railings(ship);trim(ship);ship.save()
