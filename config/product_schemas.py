"""
Product attribute schemas for different product lines.
Defines expected attributes for each category to guide extraction agents.
"""

from typing import Optional, List
from pydantic import BaseModel, Field

# Base schema for all products
class BaseProductAttributes(BaseModel):
    """Base attributes common to all products"""
    item_code: str = Field(description="Unique item identifier")
    description: str = Field(description="Original product description")
    product_line: int = Field(description="Product line code")
    product_line_desc: str = Field(description="Product line description")
    extraction_confidence: float = Field(ge=0, le=100, description="Confidence score 0-100")
    notes: Optional[str] = Field(default=None, description="Any extraction notes or warnings")


# Corrugated Box Attributes (353 items - Product Line 1200)
class CorrugatedBoxAttributes(BaseProductAttributes):
    """Attributes for corrugated boxes and containers"""
    length_inches: Optional[float] = Field(default=None, description="Box length in inches")
    width_inches: Optional[float] = Field(default=None, description="Box width in inches")
    height_inches: Optional[float] = Field(default=None, description="Box height/depth in inches")
    ect_rating: Optional[str] = Field(default=None, description="Edge Crush Test rating (e.g., 32ECT, 44ECT)")
    flute_type: Optional[str] = Field(default=None, description="Corrugation flute type (C, B, E, etc.)")
    material: Optional[str] = Field(default=None, description="Material type (Kraft, White, etc.)")
    box_style: Optional[str] = Field(default=None, description="Box style (RSC, FOL, etc.)")
    units_per_bundle: Optional[int] = Field(default=None, description="Units per bundle")
    units_per_pallet: Optional[int] = Field(default=None, description="Units per pallet")
    pallet_size: Optional[str] = Field(default=None, description="Pallet dimensions (e.g., 48X40)")
    print_options: Optional[str] = Field(default=None, description="Printing specifications")


# Poly Bag Attributes (120 items - Product Line 1400)
class PolyBagAttributes(BaseProductAttributes):
    """Attributes for poly bags and pouches"""
    length_inches: Optional[float] = Field(default=None, description="Bag length in inches")
    width_inches: Optional[float] = Field(default=None, description="Bag width in inches")
    gusset_inches: Optional[float] = Field(default=None, description="Gusset size in inches")
    thickness_mil: Optional[float] = Field(default=None, description="Thickness in mil")
    material_type: Optional[str] = Field(default=None, description="Material (LDPE, HDPE, LLDPE, etc.)")
    closure_type: Optional[str] = Field(default=None, description="Closure type (zipper, seal, open, etc.)")
    color: Optional[str] = Field(default=None, description="Bag color")
    special_features: Optional[List[str]] = Field(default=None, description="Special features (anti-static, FDA, etc.)")
    units_per_case: Optional[int] = Field(default=None, description="Units per case")
    units_per_pallet: Optional[int] = Field(default=None, description="Units per pallet")


# Stretch Film Attributes (91 items - Product Line 1100)
class StretchFilmAttributes(BaseProductAttributes):
    """Attributes for hand and machine stretch film"""
    width_inches: Optional[float] = Field(default=None, description="Film width in inches")
    gauge_thickness: Optional[int] = Field(default=None, description="Gauge thickness (e.g., 80ga)")
    length_feet: Optional[int] = Field(default=None, description="Roll length in feet")
    film_type: Optional[str] = Field(default=None, description="Film type (Cast, Blown)")
    application: Optional[str] = Field(default=None, description="Application type (Hand, Machine)")
    color: Optional[str] = Field(default=None, description="Film color (Clear, Black, etc.)")
    core_size_inches: Optional[float] = Field(default=None, description="Core diameter in inches")
    rolls_per_case: Optional[int] = Field(default=None, description="Rolls per case")
    cases_per_skid: Optional[int] = Field(default=None, description="Cases per skid/pallet")


# EPE Foam Attributes (78 items - Product Line 3020)
class EPEFoamAttributes(BaseProductAttributes):
    """Attributes for EPE foam sheets and rolls"""
    length_inches: Optional[float] = Field(default=None, description="Sheet/roll length in inches")
    width_inches: Optional[float] = Field(default=None, description="Sheet/roll width in inches")
    thickness_inches: Optional[float] = Field(default=None, description="Foam thickness in inches")
    density: Optional[str] = Field(default=None, description="Foam density rating")
    color: Optional[str] = Field(default=None, description="Foam color")
    perforation: Optional[bool] = Field(default=None, description="Whether perforated")
    perforation_interval_inches: Optional[float] = Field(default=None, description="Perforation interval")
    sheets_per_bundle: Optional[int] = Field(default=None, description="Sheets per bundle")
    form_factor: Optional[str] = Field(default=None, description="Sheet or Roll")


# Bubble Wrap Attributes (63 items - Product Line 3010)
class BubbleWrapAttributes(BaseProductAttributes):
    """Attributes for bubble wrap rolls and sheets"""
    width_inches: Optional[float] = Field(default=None, description="Bubble wrap width in inches")
    length_feet: Optional[float] = Field(default=None, description="Roll length in feet")
    bubble_size_inches: Optional[float] = Field(default=None, description="Bubble diameter (e.g., 0.5)")
    layers: Optional[int] = Field(default=None, description="Number of layers (1, 2, 3-ply)")
    perforation_inches: Optional[float] = Field(default=None, description="Perforation interval")
    material: Optional[str] = Field(default=None, description="Material type")
    color: Optional[str] = Field(default=None, description="Bubble color")
    rolls_per_pallet: Optional[int] = Field(default=None, description="Rolls per pallet")


# Tape Attributes (Multiple product lines 1300, 1302, 1304)
class TapeAttributes(BaseProductAttributes):
    """Attributes for packaging tapes"""
    width_inches: Optional[float] = Field(default=None, description="Tape width in inches")
    length_yards: Optional[int] = Field(default=None, description="Roll length in yards")
    thickness_mil: Optional[float] = Field(default=None, description="Tape thickness in mil")
    adhesive_type: Optional[str] = Field(default=None, description="Adhesive type (Hot Melt, Acrylic, etc.)")
    tape_type: Optional[str] = Field(default=None, description="Tape type (Carton Sealing, Filament, etc.)")
    color: Optional[str] = Field(default=None, description="Tape color")
    rolls_per_case: Optional[int] = Field(default=None, description="Rolls per case")


# Generic Attributes (for miscellaneous items)
class GenericProductAttributes(BaseProductAttributes):
    """Generic attributes for products that don't fit other categories"""
    dimensions: Optional[str] = Field(default=None, description="General dimensions")
    material: Optional[str] = Field(default=None, description="Primary material")
    weight: Optional[str] = Field(default=None, description="Weight or weight capacity")
    color: Optional[str] = Field(default=None, description="Color")
    units_per_package: Optional[int] = Field(default=None, description="Units per package")
    special_features: Optional[List[str]] = Field(default=None, description="Any special features")


# Product Line to Schema Mapping
PRODUCT_LINE_SCHEMAS = {
    1200: CorrugatedBoxAttributes,  # CORRUGATED - STOCK
    1400: PolyBagAttributes,         # POLY - BAG
    1100: StretchFilmAttributes,     # STRETCH FILM - HAND
    1110: StretchFilmAttributes,     # STRETCH FILM - MACHINE
    1125: StretchFilmAttributes,     # STRETCH FILM - COLORED
    3020: EPEFoamAttributes,         # FOAM - EPE
    3010: BubbleWrapAttributes,      # BUBBLE - ROLLS
    1300: TapeAttributes,            # TAPE
    1302: TapeAttributes,            # TAPE - HOT MELT MACHINE
    1304: TapeAttributes,            # TAPE - ACRYLIC MACHINE
    # Add more mappings as needed
}


def get_schema_for_product_line(product_line_code: int) -> type[BaseProductAttributes]:
    """Get the appropriate schema class for a product line"""
    return PRODUCT_LINE_SCHEMAS.get(product_line_code, GenericProductAttributes)


def get_schema_description(product_line_code: int) -> str:
    """Get a description of expected attributes for a product line"""
    schema = get_schema_for_product_line(product_line_code)
    
    # Extract field descriptions
    fields = []
    for field_name, field_info in schema.model_fields.items():
        if field_name not in ['item_code', 'description', 'product_line', 'product_line_desc', 
                              'extraction_confidence', 'notes']:
            desc = field_info.description or field_name
            required = "Required" if field_info.is_required() else "Optional"
            fields.append(f"- {field_name}: {desc} ({required})")
    
    return "\n".join(fields)
