"""
Module to handle anything related to images and buttons (images that result in a click) we use.
"""

from dataclasses import dataclass
from enum import auto
from enum import StrEnum
from random import Random

from alune import helpers


@dataclass
class Coordinate:
    """
    Class to represent a coordinate on the screen.
    """

    x: int
    y: int

    def clone(self):
        """
        Get a clone of the coordinate, safe for modification.

        Returns:
            The cloned coordinate.
        """
        return Coordinate(x=self.x, y=self.y)

    def add(self, x: int, y: int):
        """
        Add the given values to the current coordinates.

        Returns:
             The modified coordinate object.
        """
        self.x += x
        self.y += y
        return self


@dataclass
class BoundingBox:
    """
    A dataclass holding information about a bounding box,
    a rectangle of two coordinate sets.
    """

    min_x: int
    min_y: int
    max_x: int
    max_y: int

    def to_tuple(self) -> tuple[int, int, int, int]:
        """
        Converts the bounding box to a tuple.

        Returns:
            A tuple, ordered min_x, min_y, max_x, max_y.

        """
        return self.min_x, self.min_y, self.max_x, self.max_y

    def get_width(self) -> int:
        """
        Get the width of the bounding box.

        Returns:
            The width as an integer.
        """
        return self.max_x - self.min_x

    def get_height(self) -> int:
        """
        Get the height of the bounding box.

        Returns:
            The height as an integer.
        """
        return self.max_y - self.min_y

    def get_random_point(self, random: Random) -> Coordinate:
        """
        Get a random point within this bounding box.

        Args:
            random: An instance of Random to be used.

        Returns:
            A random coordinate within the bounding box.
        """
        return Coordinate(
            random.randint(self.min_x, self.max_x),
            random.randint(self.min_y, self.max_y),
        )

    def is_inside(self, coordinate: Coordinate) -> bool:
        """
        Check if a coordinate is inside this bounding box.

        Args:
             coordinate: The coordinate to check.

        Returns:
            Whether the coordinate is inside this bounding box.
        """
        return self.min_x <= coordinate.x <= self.max_x and self.min_y <= coordinate.y <= self.max_y


class Image(StrEnum):
    """
    An image enum which holds the path to the image as a value.
    """

    # noinspection PyMethodParameters
    # pylint: disable-next=no-self-argument,redefined-outer-name
    def _generate_next_value_(name, start, count, last_values):
        """
        The effective method called by auto().

        Args:
            name: The name of the enum key.
            start: Not used in StrEnum.
            count: Not used in StrEnum.
            last_values: Not used in StrEnum.

        Returns:
            The value that the key should have.
        """
        return helpers.get_resource_path(f"alune/images/{name.lower()}.png")

    RITO_LOGO = auto()
    CANCEL_QUEUE = auto()
    INVITE_FRIENDS = auto()
    INVITE_FRIENDS_DISABLED = auto()
    TEAM_PLANNER = auto()
    ACCEPTED = auto()
    COMPOSITION = auto()
    ITEMS = auto()
    FIRST_PLACE = auto()
    BACK = auto()
    SETTINGS = auto()
    PICK_AUGMENT = auto()
    CAROUSEL = auto()
    COLLAPSE_TOP_BAR = auto()
    PHASE_3_2_FULL = auto()
    NORMAL_GAME = auto()
    OPENGL_UPDATE_NOTICE = auto()


class Trait(StrEnum):
    """
    The same as ImageEnum, but images are intentionally in a different place and will
    change with each set.
    """

    # noinspection PyMethodParameters
    # pylint: disable-next=no-self-argument,redefined-outer-name
    def _generate_next_value_(name, start, count, last_values):
        return helpers.get_resource_path(f"alune/images/traits/{name.lower()}.png")

    @classmethod
    def get_default_traits(cls):
        """
        Gets a list of default traits the bot should use.

        Returns:
            A list of the traits to be played by default, if the user misconfigures.
        """
        return [cls.VANGUARD, cls.SNIPER]

    # ANIMA = auto()  # TODO: capture real mobile shop trait icon
    ARBITER = auto()
    BASTION = auto()
    BEACH_POP = auto()
    BODYGUARD = auto()
    BRAWLER = auto()
    # BULWARK = auto()  # TODO: capture real mobile shop trait icon
    CHALLENGER = auto()
    CHOOSE_TRAIT = auto()
    CHOREOGRAPHER = auto()
    COLLAB = auto()
    # COMMANDER = auto()  # TODO: capture real mobile shop trait icon
    COMPOSER = auto()
    CONDUIT = auto()
    COUNTRY = auto()
    DARK_LADY = auto()
    DARK_STAR = auto()
    DISCO = auto()
    # DIVINE_DUELIST = auto()  # TODO: capture real mobile shop trait icon
    # DOOMER = auto()  # TODO: capture real mobile shop trait icon
    EDM = auto()
    ENCORE = auto()
    # ERADICATOR = auto()  # TODO: capture real mobile shop trait icon
    # FACTORY_NEW = auto()  # TODO: capture real mobile shop trait icon
    FATEWEAVER = auto()
    FREESTYLE = auto()
    FRONTMAN = auto()
    # GALAXY_HUNTER = auto()  # TODO: capture real mobile shop trait icon
    GLITTERBOMB = auto()
    GUN_GODDESS = auto()
    HEARTSTEEL = auto()
    HEAVENSCALE = auto()
    HITMAKER = auto()
    HYPEMAN = auto()
    HYPERPOP = auto()
    ILLBEATS = auto()
    INDIE = auto()
    IONIC_SPARK = auto()
    JAZZ = auto()
    JUGGERNAUT = auto()
    KDA = auto()
    MALZAHAR = auto()
    MANAGER = auto()
    MARAUDER = auto()
    MARIACHI = auto()
    MECHA = auto()
    MEEPLE = auto()
    MELODICHEART = auto()
    N_O_V_A = auto()
    ONEMONSTERBAND = auto()
    ORACLE = auto()
    # PARTY_ANIMAL = auto()  # TODO: capture real mobile shop trait icon
    PENTAKILL = auto()
    PRIMORDIAN = auto()
    PRODIGY = auto()
    PRODUCER = auto()
    PSIONIC = auto()
    REDEEMER = auto()
    RENEGADE = auto()
    REPLICATOR = auto()
    RISINGSTAR = auto()
    RNB = auto()
    ROCK = auto()
    ROGUE = auto()
    SHEPHERD = auto()
    SLAYER = auto()
    SNIPER = auto()
    SPACE_GROOVE = auto()
    STARGAZER = auto()
    SUPERSTAR = auto()
    SWIFTSTRIKER = auto()
    SYNCHMANCER = auto()
    TIMEBREAKER = auto()
    TRICKSHOT = auto()
    TRUE_DAMAGE = auto()
    VANGUARD = auto()
    VIRTUOSO = auto()
    VOYAGER = auto()
    WINDBLESSED = auto()


class ClickButton:  # pylint: disable=too-few-public-methods
    """
    A button which can and will be clicked.
    """

    def __init__(self, click_box: BoundingBox):
        """
        Create a ClickButton.

        Args:
             click_box: The bounding box in which the button can be clicked.
        """
        self.click_box = click_box


class ImageButton:  # pylint: disable=too-few-public-methods
    """
    A button which can and will be clicked, which also holds an Image the button is
    recognized by.
    """

    def __init__(self, click_box: BoundingBox, capture_area: BoundingBox | None = None):
        """
        Create an ImageButton.

        Args:
            click_box: The bounding box in which the button can be clicked.
            capture_area: An optional area that limits in which we recognize the button.
        """
        self.click_box = click_box
        self.capture_area = capture_area
        self.image_path = None

    def set_image_path(self, button_name: str):
        """
        Sets the path to the image. Set automatically on module load of images.py.

        Args:
            button_name: The file name of the button, without extension.
        """
        self.image_path = helpers.get_resource_path(f"alune/images/buttons/{button_name}.png")


@dataclass
class Button:
    """
    Class which holds all buttons the bot recognizes and clicks.
    """

    # Buttons with an image, the variable name must be the same as the image name.
    play = ImageButton(BoundingBox(890, 575, 1165, 655))
    accept = ImageButton(BoundingBox(516, 532, 764, 580))
    exit_queue = ImageButton(BoundingBox(720, 580, 788, 648))
    exit_now = ImageButton(
        click_box=BoundingBox(545, 412, 733, 450),
        capture_area=BoundingBox(525, 395, 755, 468),
    )
    check = ImageButton(
        click_box=BoundingBox(560, 380, 716, 428),
        capture_area=BoundingBox(520, 345, 756, 455),
    )
    check_surrender = ImageButton(
        click_box=BoundingBox(655, 400, 810, 448),
        capture_area=BoundingBox(635, 385, 830, 465),
    )
    check_choice = ImageButton(
        click_box=BoundingBox(656, 406, 830, 460),
        capture_area=BoundingBox(435, 390, 845, 475),
    )
    opengl_update_ok = ClickButton(BoundingBox(550, 420, 730, 476))
    buy_xp = ImageButton(
        click_box=BoundingBox(20, 600, 120, 690),
        capture_area=BoundingBox(10, 580, 130, 705),
    )
    buy_xp_disabled = ImageButton(
        click_box=BoundingBox(20, 600, 120, 690),
        capture_area=BoundingBox(10, 580, 130, 705),
    )
    return_to_board = ImageButton(
        click_box=BoundingBox(1155, 595, 1242, 682),
        capture_area=BoundingBox(1128, 568, 1269, 709),
    )
    choose_one = ImageButton(
        click_box=BoundingBox(636, 91, 693, 186),
        capture_area=BoundingBox(1128, 568, 1269, 709),
    )
    choose_one_hidden = ImageButton(
        click_box=BoundingBox(1155, 595, 1242, 682),
        capture_area=BoundingBox(1128, 568, 1269, 709),
    )

    # Buttons without an image.
    store_card_one = ClickButton(BoundingBox(305, 20, 495, 255))
    store_card_two = ClickButton(BoundingBox(502, 20, 692, 255))
    store_card_three = ClickButton(BoundingBox(698, 20, 888, 255))
    store_card_four = ClickButton(BoundingBox(894, 20, 1084, 255))
    store_card_five = ClickButton(BoundingBox(1090, 20, 1275, 255))
    augment_one = ClickButton(BoundingBox(195, 160, 435, 535))
    augment_two = ClickButton(BoundingBox(520, 160, 760, 535))
    augment_three = ClickButton(BoundingBox(845, 160, 1085, 535))
    augment_one_roll = ClickButton(BoundingBox(285, 590, 345, 645))
    augment_two_roll = ClickButton(BoundingBox(610, 590, 670, 645))
    augment_three_roll = ClickButton(BoundingBox(935, 590, 995, 645))
    surrender = ClickButton(BoundingBox(395, 575, 545, 610))
    expand_top_bar = ClickButton(BoundingBox(828, 6, 852, 24))

    @classmethod
    def get_store_cards(cls):
        """
        Utility method to get all five store card buttons.

        Returns:
             List of all five store card ClickButtons.
        """
        return [
            cls.store_card_one,
            cls.store_card_two,
            cls.store_card_three,
            cls.store_card_four,
            cls.store_card_five,
        ]

    @classmethod
    def get_augments(cls):
        """
        Utility method to get all three augment buttons.

        Returns:
            List of all three augment ClickButtons.
        """
        return [
            cls.augment_one,
            cls.augment_two,
            cls.augment_three,
        ]

    @classmethod
    def get_augment_rolls(cls):
        """
        Utility method to get all three augment buttons.

        Returns:
            List of all three augment ClickButtons.
        """
        return [
            cls.augment_one_roll,
            cls.augment_two_roll,
            cls.augment_three_roll,
        ]


# Assigns the variable name of an ImageButton to the image path.
for name, button in vars(Button).items():
    if name.startswith("__") or not isinstance(button, ImageButton):
        continue

    button.set_image_path(name)
