#!/usr/bin/env python3

import asyncio
import time
from playwright.async_api import async_playwright

async def click_buttons_repeatedly(
    url: str,
    button1_selector: str,
    button2_selector: str,
    delay_between_clicks: float = 1.0,
    delay_between_cycles: float = 2.0,
    max_cycles: int = None
):
    """
    Automate clicking two buttons repeatedly on an existing web page.

    Args:
        url: The URL of the page (can be localhost if already logged in)
        button1_selector: CSS selector for the first button
        button2_selector: CSS selector for the second button
        delay_between_clicks: Delay in seconds between clicking button1 and button2
        delay_between_cycles: Delay in seconds between each complete cycle
        max_cycles: Maximum number of cycles to run (None for infinite)
    """

    async with async_playwright() as p:
        # Launch browser in non-headless mode so you can see what's happening
        browser = await p.chromium.launch(headless=False)

        # Create a new context and page
        context = await browser.new_context()
        page = await context.new_page()

        print(f"Navigating to: {url}")
        await page.goto(url)

        # Wait for page to load
        await page.wait_for_load_state('networkidle')

        print("Page loaded. Starting automation...")
        print(f"Button 1 selector: {button1_selector}")
        print(f"Button 2 selector: {button2_selector}")
        print(f"Max cycles: {'infinite' if max_cycles is None else max_cycles}")
        print("Press Ctrl+C to stop\n")

        cycle = 0
        try:
            while max_cycles is None or cycle < max_cycles:
                cycle += 1
                print(f"Cycle {cycle}:")

                # Click first button
                try:
                    print(f"  Clicking button 1: {button1_selector}")
                    await page.click(button1_selector)
                    await asyncio.sleep(delay_between_clicks)
                except Exception as e:
                    print(f"  Error clicking button 1: {e}")

                # Click second button
                try:
                    print(f"  Clicking button 2: {button2_selector}")
                    await page.click(button2_selector)
                except Exception as e:
                    print(f"  Error clicking button 2: {e}")

                print(f"  Cycle {cycle} complete")

                # Wait before next cycle
                if max_cycles is None or cycle < max_cycles:
                    print(f"  Waiting {delay_between_cycles}s before next cycle...")
                    await asyncio.sleep(delay_between_cycles)

        except KeyboardInterrupt:
            print(f"\nStopped by user after {cycle} cycles")

        print("Automation complete. Browser will stay open.")
        # Keep browser open so you can see the final state
        input("Press Enter to close browser...")

        await browser.close()

if __name__ == '__main__':
    # Configuration - modify these values for your specific use case

    # The URL of your page (use the actual URL where you're logged in)
    PAGE_URL = "https://github.com/notifications/subscriptions"  # Change this to your page URL

    # CSS selectors for your buttons
    # You can find these by right-clicking on the button in browser dev tools
    # Examples:
    # - By ID: "#submit-button"
    # - By class: ".btn-primary"
    # - By text: 'text="Submit"'
    # - By attribute: '[data-test="submit-btn"]'
    BUTTON_1_SELECTOR = '[data-check-all]'  # Change this to your first button selector
    BUTTON_2_SELECTOR = 'text="Unsubscribe"'  # Change this to your second button selector

    # Timing configuration (in seconds)
    DELAY_BETWEEN_CLICKS = 1.0     # Time between clicking button 1 and button 2
    DELAY_BETWEEN_CYCLES = 3.0     # Time between complete cycles
    MAX_CYCLES = None              # Set to a number to limit cycles, or None for infinite

    # Run the automation
    asyncio.run(click_buttons_repeatedly(
        url=PAGE_URL,
        button1_selector=BUTTON_1_SELECTOR,
        button2_selector=BUTTON_2_SELECTOR,
        delay_between_clicks=DELAY_BETWEEN_CLICKS,
        delay_between_cycles=DELAY_BETWEEN_CYCLES,
        max_cycles=MAX_CYCLES
    ))
