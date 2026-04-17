from .wildcards import WildcardLoader, WildcardInjector

NODE_CLASS_MAPPINGS = {
    "WildcardLoader": WildcardLoader,
    "WildcardInjector": WildcardInjector,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "WildcardLoader": "Wildcard Loader",
    "WildcardInjector": "Wildcard Injector (Dynamic)",
}
