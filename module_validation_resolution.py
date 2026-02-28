#Substance painter API required imports
import substance_painter.logging


res_requirements = {
    "Props" : [1024, 1024],
    "Weapons" : [2048, 2048],
    "Characters" : [4099, 4096]
}


def get_required_res_from_asset_type(asset_type):
    required_res = res_requirements.get(asset_type)
    if required_res is None:
        strict_res_values = min(res_requirements.values(), key=sum)
        required_res_width, required_res_height = strict_res_values
        substance_painter.logging.log(severity= substance_painter.logging.WARNING,
                                      channel = "Custom Exporter", 
                                      message= f"There is no resolution budget defined for the asset type {asset_type}.\
                                                Fallback to the default {required_res}")
    else:
        required_res_width, required_res_height = required_res
    return required_res_width, required_res_height

def validate_res(asset_type, current_texture_set_res):
    is_validation_passed = None
    validation_details = None

    required_res_width, required_res_height = get_required_res_from_asset_type(asset_type)
    if current_texture_set_res.width > required_res_width or current_texture_set_res.height > required_res_height:
        is_validation_passed = False
        validation_details = f"Current resolution for Texture set is {current_texture_set_res.width} x {current_texture_set_res.height}, \
                            \nWhich is larger than the max allowed resolution for the current Asset Type ({asset_type}):\
                            \n{required_res_width} x {required_res_height}"
    else:
        is_validation_passed = True
        validation_details = "Validation Passed. Nicely done!"

    return is_validation_passed, validation_details