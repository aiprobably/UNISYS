DUMMY_JIRA_TICKET = """
Title: [BUG-987] checkout button stays disabled after removing out-of-stock item

Description:
when a user adds an item that later goes out of stock and them removes it from the cart,
the checkout button remains disbaled even though the cart is now valid.

Steps to reproduce:
1. Add Item A (in stock) and item b(in stock) in cart
2. item b goes out of stock (simulated by stock service)
3. attempt checkout - button is correctly diabaled
4. remove item b from cart
5. checkout button remains disables even though cart only has valid item a

expected behaviour:
checkout button should re-enable after the out-of-stock item is removed and the 
cart returns to a valid state.

actual behaviour:
checkout button stays disables indefinitely after removal.

Acceptance criteria:
- Button should re-enable after removal of the out-of-stock item
- works for both single-item and multi-item cart
- stock valildation should be re-triggered on item removal
- no regression on existing checkout flows

Priority:
reporter: QA-Team
afttected version : v2.3.1
environment : production + staging
"""

DUMMY_REPO_CONTEXT = {
    "repo_name":"ecommerce-platform",
    "language":"Python / React",
    "files":[
        "src/checkout.py",
        "src/cart.py",
        "src/stock_service.py",
        "src/button_state_manager.py",
        "src/event_bus.py",
        "frontend/CartComponents.jsx",
        "frontend/CheckoutButton.jsx",
        "tests/test_checkout.py",
        "tests/test_cart.py",
        "tests/test_stock_service.py"
    ],
    "existing_tests":[
        "cart_add_item",
        "cart_remove_items",
        "stock_check_available",
        "stock_check_unavailable",
        "basic_checkout_flow",
        "checkout_disable_when_empty",
    ],
    "readme_summary":(
        "E-commerce app with React frontend and Fastapi backend",
        "Checkout logic lives in src/checkout.py",
        "Cart sdtate is managed in src/cart.py",
        "stock availability is polled via  src.stock_service.py",
        "button enable/disbale state is managed src/button_state_manager.py",
        "whidh subscribes to events from src/event_bus.py",
        "the frontend checkout button.jsx a 'checkoutenabled' flag from redux store"
    ),
    "recent_commits":[
        "feat : add out-of-stocl warning banner (2 days ago)",
        "fix: cart total calculation reounding error (5 days ago)",
        "refactor: extract button state logix to button_state_manager (1 week ago)",
    ],
    "known_issues":[
        "stock srvice polling interval is 30s - real-time updates not yet implemented",
        "button_state_manager does not listen to cart item removal event",
    ],
}