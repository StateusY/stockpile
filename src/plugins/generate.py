from beet import (
    Context,
    FileDeserialize,
    JsonFileBase,
    NamespaceFileScope,
    LootTable,
    ItemModel,
    Model,
    Language,
    Advancement,
    Function,
    FunctionTag,
    Texture,
    Font
)
from pydantic import BaseModel, Field
from typing import ClassVar, Literal
from PIL import Image
import logging
import copy

LOGGER = logging.getLogger(__name__)

GENERIC_INGREDIENTS = [
    "cnk:any_meat",
    "cnk:any_fish",
    "cnk:any_fruit",
    "cnk:any_mushroom",
    "cnk:any_seed",
    "cnk:any_vegetable",
    "cnk:any_disc",
    "cnk:beef_cutlets",
    "cnk:chicken_cutlets",
    "cnk:cod_fillets",
    "cnk:milk_bottle",
    "cnk:mutton_cutlets",
    "cnk:pork_cutlets",
    "cnk:rabbit_cutlets",
    "cnk:salmon_fillets",
    "minecraft:egg",
    "minecraft:water",
    "minecraft:ice",
    "cnk:cooking_oil"
]

COOKBOOK_CATEGORIES = (
    "staple",
    "snacks",
    "light",
    "hearty",
    "feasts",
    "desserts"
)

class Item(BaseModel):
    id: str
    name: str
    nutrition: float
    saturation: float
    type: str # ingredient or recipe
    tool: Literal[
        "cnk:cooking_pot",
        "cnk:mixing_bowl",
        "cnk:cutting_board"
    ] = None
    category: Literal[*COOKBOOK_CATEGORIES] = None # pyright: ignore[reportInvalidTypeForm]
    plateable: bool = False
    quantity: int = None
    loot_table: str = None

class ItemDefinition(JsonFileBase[Item]):
    scope: ClassVar[NamespaceFileScope] = ("items",)
    extension: ClassVar[str] = ".json"
    data: ClassVar[FileDeserialize[Item]] = FileDeserialize()
    model = Item

def load(ctx: Context):
    """Loads items from the item yaml file"""
    ctx.assets.fonts.setdefault(f"{ctx.project_id}:icons").data
    ctx.assets.languages.setdefault(f"{ctx.project_id}:en_us").data
    ctx.data.extend_namespace.append(ItemDefinition)
    yield
    ctx.data[ItemDefinition].clear()

def beet_default(ctx: Context):
    """Entry point for beet"""
    if not ctx.data[ItemDefinition]:
        LOGGER.error("No items found.")
        return

    generate_items(ctx)

def generate_items(ctx: Context):
    """Generate items from json files"""
    current_character = 53248 # \ud000
    for resource_location in ctx.data[ItemDefinition]:
        item = ctx.data[ItemDefinition][resource_location].data

        # Data stuff
        generate_loot_table(ctx, item)

        # Asset stuff
        generate_texture_files(ctx, item)
        add_translation(ctx, item)

        # Cookbook stuff
        current_character += 1
        generate_icon_files(ctx, item, current_character)
        generate_grant_code(ctx, item)

        if item.tool == "cnk:cooking_pot":
            generate_cooking_pot_check(ctx, item)
            generate_cooking_pot_recipe(ctx, item)
        elif item.tool == "cnk:mixing_bowl":
            generate_mixing_bowl_check(ctx, item)
            generate_mixing_bowl_recipe(ctx, item)
        elif item.tool == "cnk:cutting_board":
            generate_cutting_board_check(ctx, item)
            generate_cutting_board_recipe(ctx, item)

        # Cookbook stuff
        current_character += 1
        generate_icon_files(ctx, item, current_character)
        generate_grant_code(ctx, item)
        generate_page_register(ctx, item)

def generate_loot_table(ctx: Context, item: Item):
    """Generate a loot table for a item"""
    consumable = {}

    ctx.data[f"{ctx.project_id}:{item.id}"] = LootTable({
        "pools": [
            {
                "rolls": 1,
                "entries": [
                    {
                        "type": "minecraft:item",
                        "name": "minecraft:poisonous_potato",
                        "functions": [
                            {
                                "function": "minecraft:set_components",
                                "components": {
                                    "minecraft:item_name": {"translate":f"item.{ctx.project_id}.{item.id}", "fallback":"ERROR: RESOURCE PACK NOT ENABLED"},
                                    "minecraft:item_model": f"{ctx.project_id}:{item.id}",
                                    "minecraft:food": {"nutrition":int(item.nutrition), "saturation":item.saturation},
                                    "minecraft:consumable": consumable,
                                    "minecraft:custom_data": {"cnk":{"ingredient":{"type":item.id}}, "smithed":{"ignore":{"functionality":True, "crafting":True}}},
                                    "minecraft:lore": [{"translate":f"{ctx.project_id}.tooltip","font":f"{ctx.project_id}:tooltip","color":"white","italic":False}]
                                }
                            }
                        ]
                    }
                ]
            }
        ]
    })

    if item.quantity:
        ctx.data[f"{ctx.project_id}:drops/{item.id}"] = LootTable({
            "pools": [
                {
                "rolls": 1,
                "entries": [
                    {
                    "type": "minecraft:loot_table",
                    "value": f"{ctx.project_id}:food/{item.id}",
                    "functions": [
                        {
                        "function": "minecraft:set_count",
                        "count": {
                            "type": "minecraft:score",
                            "target": {
                            "type": "minecraft:fixed",
                            "name": "$count"
                            },
                            "score": f"{ctx.project_id}.dummy"
                        }
                        }
                    ]
                    }
                ]
                }
            ]
        })

def generate_icon_files(ctx: Context, item: Item, current_character: int):
    """Generate icon files for a recipe including cookbook icon, font character and translation key"""
    # Get item texture
    asset = ctx.assets.textures.get(f"{ctx.project_id}:item/{item.id}")
    if not asset:
        LOGGER.error(f"No asset found for recipe {item.id}, this recipe will be skipped.")
        return
        
    image = asset.image

    # Apply background for alignment
    background = Image.new("RGBA", image.size, (0, 0, 0, 1))
    icon = Image.alpha_composite(background, image)

    # Create icon
    ctx.assets[f"{ctx.project_id}:icon/item/{item.id}"] = Texture(icon)

    # Create character translation key
    lang = ctx.assets.languages[f"{ctx.project_id}:en_us"].data
    lang[f"book.item.{ctx.project_id}.{item.id}"] = chr(current_character)
    ctx.assets[f"{ctx.project_id}:en_us"] = Language(lang)

    # Add icon to font
    font = ctx.assets.fonts[f"{ctx.project_id}:icons"].data
    font.setdefault("providers", []).append(
        {
            "type": "bitmap",
            "file": f"{ctx.project_id}:icon/item/{item.id}.png",
            "ascent": 15,
            "height": 16,
            "chars": [chr(current_character)],
        }
    )
    ctx.assets[f"{ctx.project_id}:icons"] = Font(font)

def generate_grant_code(ctx: Context, item: Item):
    """Generate code for granting a item flag to the player"""
    # Generate item advancement
    custom_data = {"cnk":{"ingredient":{"type":item.id}}}
    if item.loot_table:
        custom_data = get_custom_data(ctx, item.loot_table)
        if custom_data is None:
            return

    item_advancement = f"{ctx.project_id}:cookbook/{item.id}/item"
    ctx.data[item_advancement] = Advancement({
        "parent": "cnk:cookbook/root",
        "criteria": {
            "requirement": {
            "trigger": "minecraft:inventory_changed",
            "conditions": {
                "items": [
                {
                    "items": "minecraft:poisonous_potato",
                    "predicates": {
                    "minecraft:custom_data": custom_data
                    }
                }
                ]
            }
            }
        },
        "rewards": {
            "function": f"{ctx.project_id}:cookbook/grant/{item.id}"
        }
    })

    # Generate toast advancement
    toast_advancement = f"{ctx.project_id}:cookbook/{item.id}/toast"
    ctx.data[toast_advancement] = Advancement({
        "parent": "cnk:cookbook/toasts",
        "display": {
            "title": [
                {"translate":"book.cnk.toast.background","font":"cnk.book:advancement"},
                {"translate":f"book.cnk.toast.unlock.{item.type}","font":"cnk.book:advancement_text","color":"#7b613a"}
            ],
            "icon": {
            "id": "minecraft:poisonous_potato",
            "components": {"minecraft:item_model": f"{ctx.project_id}:{item.id}"}
            },
            "description": "",
            "announce_to_chat": False
        },
        "criteria": {
            "requirement": {
                "trigger": "minecraft:impossible"
            }
        }
    })

    # Generate grant function
    ctx.data[f"{ctx.project_id}:cookbook/grant/{item.id}"] = Function([
        f"function cnk:cookbook/database/set/main {{flag:'item.{ctx.project_id}.{item.id}'}}",
        f"execute if score $set_success cnk.dummy matches 0 run return run advancement revoke @s only {item_advancement}",
        f"advancement grant @s[tag=!cnk.cookbook_unlock,tag=!cnk.no_toasts] only {toast_advancement}"
    ])

def generate_texture_files(ctx: Context, item: Item):
    """Generate texture files for a recipe including item model and item definition"""
    ctx.assets[f"{ctx.project_id}:{item.id}"] = ItemModel({
        "model": {
            "type": "minecraft:select",
            "property": "minecraft:display_context",
            "cases": [
            {
                "when": [
                "head"
                ],
                "model": {
                "type": "minecraft:model",
                "model": f"{ctx.project_id}:item/{item.id}"
                }
            }
            ],
            "fallback": {
            "type": "minecraft:model",
            "model": f"{ctx.project_id}:item/{item.id}_item"
            }
        }
    })

    ctx.assets[f"{ctx.project_id}:item/{item.id}_item"] = Model({
        "parent": "minecraft:item/generated",
        "textures": {
            "layer0": f"{ctx.project_id}:item/{item.id}_item"
        }
    })

def add_translation(ctx: Context, item: Item):
    """Adds the translation key for a given recipe"""
    lang = ctx.assets.languages[f"{ctx.project_id}:en_us"].data
    lang[f"item.{ctx.project_id}.{item.id}"] = item.name
    ctx.assets[f"{ctx.project_id}:en_us"] = Language(lang)

def generate_cooking_pot_check(ctx: Context, item: Item):
    """Generate the crafting check for a cooking pot recipe"""
    # Remove duplicates
    ingredients = list(dict.fromkeys(item.ingredients))

    recipe_check = "execute "
    for ingredient in ingredients:
        if ingredient in GENERIC_INGREDIENTS:
            # Generic, check how many were in original list
            count = recipe.ingredients.count(ingredient)

            generic = get_generic(ingredient)
            recipe_check += f"if function cnk:cooking_pot/crafting/generic/{generic} if score ${generic}_count cnk.dummy matches {count}.. "
        else:
            # Not generic, add normal check
            ingredient_check = get_ingredient_check(ingredient)
            recipe_check += f"if data storage cnk:temp cooking_pot.Items[{ingredient_check}] "

    # Finish check
    recipe_check += f"if function cnk:cooking_pot/crafting/lock run return run function {ctx.project_id}:recipes/cooking_pot/{item.id}"
    
    # Append to function
    crafting_function = ctx.data.functions[f"cnk:cooking_pot/crafting/{len(item.ingredients)}"].lines
    crafting_function.append(recipe_check)
    ctx.data[f"cnk:cooking_pot/crafting/{len(item.ingredients)}"] = Function(crafting_function)


def generate_cooking_pot_recipe(ctx: Context, item: Item):
    """Generate the recipe function for a cooking pot recipe"""
    # Remove duplicates
    ingredients = list(dict.fromkeys(item.ingredients))

    recipe_function = []
    for ingredient in ingredients:
        if ingredient in GENERIC_INGREDIENTS:
            generic = get_generic(ingredient)
            recipe_function.append(f"function cnk:recipes/remove_generic/{generic}")
        else:
            # Not generic, add normal remove
            ingredient_check = get_ingredient_check(ingredient)
            recipe_function.append(f"data modify storage cnk:temp cooking_pot.slot set from storage cnk:temp cooking_pot.Items[{ingredient_check}].Slot")
            recipe_function.append("function cnk:recipes/remove with storage cnk:temp cooking_pot")

    # Add spawn of result, if there's quantity use drops
    if item.quantity:
        recipe_function.extend([
            f"scoreboard players set $count cnk.dummy {item.quantity}",
            f"loot spawn ~ ~0.25 ~ loot {ctx.project_id}:drops/{item.id}"
        ])
    else:
        loot_table = f"{ctx.project_id}:food/{item.id}"
        if item.loot_table:
            # Override loot table
            loot_table = item.loot_table
        recipe_function.append(f"loot spawn ~ ~0.25 ~ loot {loot_table}")

    # Finish cooking
    recipe_function.append("function cnk:cooking_pot/effects/finish_cooking")

    # Append to function
    ctx.data[f"{ctx.project_id}:recipes/cooking_pot/{item.id}"] = Function(recipe_function)


def generate_mixing_bowl_check(ctx: Context, item: Item):
    """Generate the crafting check for a mixing bowl recipe"""
    # Start check
    recipe_check = f"execute if score $mixing_bowl_item_count cnk.dummy matches {len(item.ingredients)} "

    # Remove duplicates
    ingredients = list(dict.fromkeys(item.ingredients))

    # Append checks for each ingredient
    for ingredient in ingredients:
        if ingredient in GENERIC_INGREDIENTS:
            # Generic, check how many were in original list
            count = item.ingredients.count(ingredient)

            generic = get_generic(ingredient)
            recipe_check += f"if function cnk:mixing_bowl/mix/generic/{generic} if score ${generic}_count cnk.dummy matches {count}.. "
        else:
            # Not generic, add normal check
            ingredient_check = get_ingredient_check(ingredient)
            recipe_check += f"if data storage cnk:temp mixing_bowl.Items[{ingredient_check}] "

    # Finish check
    recipe_check += f"if function cnk:mixing_bowl/mix/lock run return run data modify entity @s item.components.'minecraft:custom_data'.cnk.mix_callback set value '{ctx.project_id}:recipes/mixing_bowl/{recipe.id}'"
    
    # Append to function
    crafting_function = ctx.data.functions["cnk:mixing_bowl/mix/recipes"].lines
    crafting_function.append(recipe_check)
    ctx.data["cnk:mixing_bowl/mix/recipes"] = Function(crafting_function)


def generate_mixing_bowl_recipe(ctx: Context, item: Item):
    """Generate the recipe function for a mixing bowl recipe"""
    recipe_function = []

    # Add spawn of result, if there's quantity use drops
    if item.quantity:
        recipe_function.extend([
            f"scoreboard players set $count cnk.dummy {item.quantity}",
            f"loot spawn ~ ~-0.3 ~ loot cnk:drops/{item.id}"
        ])
    else:
        loot_table = f"cnk:food/{item.id}"
        if item.loot_table:
            # Override loot table
            loot_table = recipe.loot_table
        recipe_function.append(f"loot spawn ~ ~-0.3 ~ loot {loot_table}")

    # Add byproduct handling
    for ingredient in item.ingredients:
        generic = get_generic(ingredient)
        if generic in ["milk", "water", "cooking_oil"]:
            recipe_function.append(f"function cnk:recipes/mixing_bowl/remove_generic/{generic}")

    # Clean up mixing
    recipe_function.append("function cnk:mixing_bowl/mix/clean_up")

    # Append to function
    ctx.data[f"cnk:recipes/mixing_bowl/{item.id}"] = Function(recipe_function)


def generate_cutting_board_check(ctx: Context, item: Item):
    """Generate the crafting check for a cutting board recipe"""
    # Get ingredient
    ingredient_check = get_ingredient_check(item.ingredients[0])

    # Append check to function
    crafting_function = ctx.data.functions["cnk:cutting_board/cut/recipes"].lines
    crafting_function.append(f"execute if data storage cnk:temp cutting_board.item{ingredient_check} run return run function cnk:recipes/cutting_board/{item.id}")
    ctx.data["cnk:cutting_board/cut/recipes"] = Function(crafting_function)


def generate_cutting_board_recipe(ctx: Context, item: Item):
    """Generate the recipe function for a cutting board recipe"""
    recipe_function = []

    # Add spawn of result, if there's quantity use drops
    if item.quantity:
        recipe_function.extend([
            f"scoreboard players set $count cnk.dummy {item.quantity}",
            f"loot spawn ~ ~-0.3 ~ loot cnk:drops/{item.id}"
        ])
    else:
        loot_table = f"cnk:food/{item.id}"
        if item.loot_table:
            # Override loot table
            loot_table = item.loot_table
        recipe_function.append(f"loot spawn ~ ~-0.3 ~ loot {loot_table}")

    recipe_function.append("function cnk:cutting_board/cut/finish")
    ctx.data[f"cnk:recipes/cutting_board/{recipe.id}"] = Function(recipe_function)