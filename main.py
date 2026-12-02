"""
The main class for Alune, responsible for the main loop.
"""

import asyncio
import contextlib
from dataclasses import dataclass
import importlib.metadata
import json
import os
import sys
import threading
import tkinter as tk
from urllib.error import HTTPError
from urllib.error import URLError
import urllib.request

from adb_shell.exceptions import TcpTimeoutException
from adb_shell.exceptions import UsbReadFailedError
from adb_shell.exceptions import UsbWriteFailedError
import google_play_scraper
from loguru import logger

from alune import helpers
from alune import screen
from alune.adb import ADB
from alune.config import AluneConfig
from alune.helpers import raise_and_exit
from alune.tft.app import TFTApp
from alune.ui import AluneUI

REQUIRED_SCREEN_SIZE = "1280x720"
REQUIRED_SCREEN_DENSITY = "240"


@dataclass
class _BotController:
    """Holds runtime references for UI control."""

    loop: asyncio.AbstractEventLoop | None = None
    task: asyncio.Task | None = None
    tft_app: TFTApp | None = None


async def loop_disconnect_wrapper(
    adb_instance: ADB,
    alune_config: AluneConfig,
    ui: AluneUI | None = None,
    controller: _BotController | None = None,
):
    """
    Wraps the main loop in a TcpTimeoutException catcher, to catch device disconnects.
    Attempts to re-connect once, then gives up and exits.

    Args:
        adb_instance: The adb instance to run the main loop on.
        alune_config: An instance of the alune config to use.
        ui: Optional UI instance for status/counter callbacks.
        controller: Optional controller holding the active TFTApp instance.
    """
    tft_app = TFTApp(
        adb_instance,
        alune_config,
        on_game_completed=ui.set_games_played if ui else None,
        on_pause_changed=ui.set_paused if ui else None,
    )
    if controller is not None:
        controller.tft_app = tft_app
    try:
        await tft_app.loop()
    except (TcpTimeoutException, UsbReadFailedError, UsbWriteFailedError):
        logger.warning("ADB device was disconnected, attempting one reconnect...")
        adb_instance.mark_screen_record_for_close()
        await adb_instance.load()
        adb_instance.create_screen_record_task(screen_size=REQUIRED_SCREEN_SIZE)
        if not adb_instance.is_connected():
            raise_and_exit("Could not reconnect. Please check your emulator for any errors. Exiting.")
        logger.info("Reconnected to device, continuing main loop.")
        await loop_disconnect_wrapper(adb_instance, alune_config, ui=ui, controller=controller)


async def check_phone_preconditions(adb_instance: ADB):
    """
    Checks the phone for the screen size, pixel density, memory and app (TFT) we need.

    Args:
        adb_instance: The adb instance to check the conditions on.
    """
    logger.debug("Checking screen size")
    size = await adb_instance.get_screen_size()
    if size != REQUIRED_SCREEN_SIZE:
        logger.info(f"Changing screen size from {size} to {REQUIRED_SCREEN_SIZE}.")
        await adb_instance.set_screen_size(REQUIRED_SCREEN_SIZE)
        size = await adb_instance.get_screen_size()
        if size != REQUIRED_SCREEN_SIZE:
            raise_and_exit("Failed to change the screen size -- this may require manual intervention!")

    logger.debug("Checking screen density")
    density = await adb_instance.get_screen_density()
    if density != REQUIRED_SCREEN_DENSITY:
        logger.info(f"Changing dpi from {density} to {REQUIRED_SCREEN_DENSITY}.")
        await adb_instance.set_screen_density()

    logger.debug("Checking memory")
    if await adb_instance.get_memory() < 4_000_000:
        logger.warning("Your device has less than 4GB of memory, lags may occur.")

    logger.debug("Checking if TFT is installed")
    if not await adb_instance.is_tft_installed():
        await adb_instance.reset_device()
        raise_and_exit("TFT is not installed, please install it to continue. Exiting.")

    logger.debug("Checking TFT app version")
    installed_version = await adb_instance.get_tft_version()
    try:
        country = "vn" if adb_instance.tft_package_name.endswith("vn") else "us"
        play_store_version = google_play_scraper.app(adb_instance.tft_package_name, country=country)["version"]
    except (URLError, google_play_scraper.exceptions.GooglePlayScraperException) as exc:
        logger.opt(exception=exc).debug("Error while getting Google Play TFT app version.")
        logger.warning(
            "Could not get the newest TFT app version from Google. Assuming the app is on the newest version."
        )
        play_store_version = installed_version

    if helpers.is_version_string_newer(play_store_version, installed_version, ignore_minor_mismatch=True):
        logger.warning(
            f"A new major version of the TFT app is available ({play_store_version.strip()} vs "
            f"{installed_version.strip()}). Continuing anyway."
        )

    logger.debug("Checking if TFT is active")
    if not await adb_instance.is_tft_active():
        logger.debug("TFT is not active, starting it")
        await adb_instance.start_tft_app()


async def check_alune_version():
    """
    Checks the remote version against the local version and prints out a warning if remote is newer.
    """
    local_version = importlib.metadata.version("Alune")
    try:
        with urllib.request.urlopen("https://api.github.com/repos/muitenphale/Alune/releases/latest") as remote_release:
            remote_version = json.loads(remote_release.read().decode("utf-8"))["tag_name"].replace("v", "")
            if helpers.is_version_string_newer(remote_version, local_version):
                logger.warning(
                    "A newer version is available. "
                    "You can download it at https://github.com/muitenphale/Alune/releases/latest"
                )
                return
    except (HTTPError, URLError):
        logger.debug("Remote is not reachable, assuming local is newer.")

    logger.info("You are running the latest version.")


async def handle_exit(adb_instance: ADB):
    """
    Method that handles the exit logic. It stops the current ADB session as it may be poisoned
    and then attempts to start a new session in order to reset the phone size and density.
    Finally it closes this session as well.
    """
    await asyncio.shield(adb_instance.close())

    logger.warning("Attempting to reset phone changes. If this fails on a real device, please restart it.")
    with contextlib.suppress(Exception):
        await adb_instance.load()
        await adb_instance.reset_device()
        await adb_instance.close()


async def main(  # pylint: disable=too-many-branches
    ui: AluneUI | None = None,
    controller: _BotController | None = None,
    config: AluneConfig | None = None,
):
    """
    Main method, loads ADB connection, checks if the phone is ready to be used and
    finally loops the main app loop in a device disconnect catch wrapper.
    """
    logs_path = helpers.get_application_path("alune-output/logs")
    os.makedirs(logs_path, exist_ok=True)
    logger.add(logs_path + "/{time}.log", level="DEBUG", retention=10)

    config = config or AluneConfig()
    if config.get_log_level() != "DEBUG":
        # Loguru does not have a setLevel method since it works different from traditional loggers.
        # This removes the default logger and re-adds it at a new level.
        with contextlib.suppress(ValueError):
            logger.remove(0)
        if sys.stderr is not None:
            logger.add(
                sys.stderr,
                format=(
                    "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
                    "<level>{level: <8}</level> - "
                    "<level>{message}</level>"
                ),
                level=config.get_log_level(),
            )

    if ui is not None:
        logger.add(ui.log_sink, level=config.get_log_level())

    try:
        await check_alune_version()

        adb_instance = ADB(config)

        await adb_instance.load()
        if not adb_instance.is_connected():
            logger.error("There is no ADB device ready. Exiting.")
            return

        if adb_instance.is_usb:
            logger.info("USB device is connected, lowering image match precision.")
            screen.DEFAULT_PRECISION = 0.75
            await adb_instance.enable_stay_awake()

        logger.debug("ADB is connected, checking phone and app details")
        await check_phone_preconditions(adb_instance)

        if config.should_use_screen_record():
            logger.info("The bot will use live screen recording for image searches.")
            adb_instance.create_screen_record_task(screen_size=REQUIRED_SCREEN_SIZE)
            while await adb_instance.get_screen() is None:
                logger.debug("Waiting for frame data to become available...")
                await asyncio.sleep(0.5)
            logger.debug("Frames are now available.")

        logger.info("Connected to ADB and device is set up correctly, starting main loop.")

        if config.should_surrender():
            logger.info(
                "The bot will surrender early. "
                "This is recommended for passes that get experience per game, like the basic TFT passes."
            )
        else:
            logger.info(
                "The bot will play out games. "
                "This is recommended for passes that get experience for play time, like the event passes."
            )

        try:
            await loop_disconnect_wrapper(adb_instance, config, ui=ui, controller=controller)
        except (KeyboardInterrupt, asyncio.CancelledError):
            with contextlib.suppress(asyncio.TimeoutError, Exception):
                await asyncio.wait_for(handle_exit(adb_instance), timeout=4.0)
            logger.info("Thanks for using Alune, see you next time!")
        except Exception as e:  # pylint: disable=broad-exception-caught
            logger.exception(e)
            logger.warning(
                "Due to an error, we are exiting Alune in 10 seconds. You can find all logs in alune-output/logs."
            )
            with contextlib.suppress(asyncio.TimeoutError, Exception):
                await asyncio.wait_for(handle_exit(adb_instance), timeout=4.0)
            await asyncio.sleep(10)
    finally:
        if ui is not None:
            ui.close()


def _run_with_ui():
    """Start the Tkinter UI on the main thread and the async bot in a background thread."""
    config = AluneConfig()
    controller = _BotController()

    def on_pause_toggle():
        if controller.tft_app is not None and controller.loop is not None:
            controller.loop.call_soon_threadsafe(controller.tft_app.toggle_pause)
        else:
            logger.warning("Bot is still initializing, please wait a moment before pausing.")

    def on_stop():
        if controller.loop is not None and controller.task is not None:
            controller.loop.call_soon_threadsafe(controller.task.cancel)

    def on_surrender_toggle(enabled: bool):
        config.set_surrender_early(enabled)
        logger.info(f"Early surrender {'enabled' if enabled else 'disabled'}.")

    def on_traits_changed(selected_traits):
        updated = config.set_traits(selected_traits)
        logger.info(f"Updated traits: {[t.name.lower() for t in updated]}")
        return updated

    def on_settings_saved(settings):
        config.update_settings(settings)
        logger.info("Configuration updated and saved to config.yaml.")

    ui = AluneUI(
        config=config,
        version=importlib.metadata.version("Alune"),
        on_pause_toggle=on_pause_toggle,
        on_stop=on_stop,
        on_surrender_toggle=on_surrender_toggle,
        on_traits_changed=on_traits_changed,
        on_settings_saved=on_settings_saved,
    )

    async def runner():
        controller.loop = asyncio.get_running_loop()
        controller.task = asyncio.current_task()
        await main(ui=ui, controller=controller, config=config)

    bot_thread = threading.Thread(target=lambda: asyncio.run(runner()), daemon=True)
    bot_thread.start()
    ui.run()
    bot_thread.join(timeout=1.5)


if __name__ == "__main__":
    try:
        _run_with_ui()
    except tk.TclError:
        asyncio.run(main())
