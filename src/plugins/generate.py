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

class Item(BaseModel):
    id: str
    name: str

class ItemDefinition(JsonFileBase[Item]):
    scope: ClassVar[NamespaceFileScope] = ("items",)
    extension: ClassVar[str] = ".json"
    data: ClassVar[FileDeserialize[Item]] = FileDeserialize()
    model = Item

def load(ctx: Context):
    """Loads items from the item yaml file"""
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
    """Generate hats from json files"""
    for resource_location in ctx.data[ItemDefinition]:
        item = ctx.data[ItemDefinition][resource_location].data

        # Data stuff
        generate_loot_table(ctx, item)

        # Asset stuff
        generate_texture_files(ctx, item)
        add_translation(ctx, item)

def generate_loot_table(ctx: Context, item: Item):
    """Generate a loot table for a item"""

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
                                    "!minecraft:food": {},
                                    "!minecraft:consumable": {},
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

