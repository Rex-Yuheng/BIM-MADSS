"""Fixed held-byte installed Source loader proposal.

This module loads the declared Source engineering profile only. Genuine imports,
original bytes and original export references create no installation, actor,
runtime, Reader, release, scientific or Store permission. The independent
production runtime/provisioning producer Source is not delivered by this loader.
The existing physical custody owner opens, replays and closes every descriptor;
this loader borrows that same owner and never creates a Store or file handle.
"""
from __future__ import annotations

import builtins
import hashlib
import importlib.machinery
import importlib.util
from importlib._bootstrap_external import _NamespacePath
import ntpath
import sys
from types import CodeType, FunctionType, MappingProxyType, ModuleType

from . import installed_package_closure as _catalog
from .installed_package_closure import LocalClosureCustody, ParsedLocalClosure
from .installed_original_file_custody import safe_relative_path

SCHEMA_VERSION = "mas-fixed-installed-source-load/0.1-source-proposed"
ENGINEERING_PROFILE = ("mas-local-installed-source", "0.1-source-proposed")
OWN_MODULE = "mas_installed_product.installed_source_loader"
OWN_RELATIVE_PATH = "mas_installed_product/installed_source_loader.py"
BOOTSTRAP_MODULES = (
    "mas_installed_product",
    "mas_installed_product.installed_original_file_custody",
    "mas_installed_product.installed_package_closure",
    "mas_installed_product.installed_source_loader",
)
NO_GRANTS = MappingProxyType({
    "installation_qualification_created": False,
    "actor_qualification_created": False,
    "runtime_qualification_created": False,
    "reader_qualification_created": False,
    "scientific_ready": False,
    "release_admitted": False,
    "new_machine_input_allowed": False,
    "current_activation": False,
    "production_consumption_allowed": False,
})
PRODUCTION_PRODUCER_STATE = "LOCAL_RUNTIME_PROVISIONING_ACCEPTANCE_SOURCE_NOT_DELIVERED"
LOCAL_MUTABLE_STATE_NAMES = ("_FAILURES", "_FINITE_SOURCE_PEER_CAPSULES")
_FAILURES = {}

# These four fixed Source roles require the same genuine preloaded jsonschema
# runtime exports. Held runtime bytes/origins are still checked independently.
_EXTERNAL_IMPORT_REQUIREMENTS = (
    ("mas_installed_product.backend.material_scientific_reader", "jsonschema",
     ("Draft202012Validator",)),
    ("mas_installed_product.backend.material_scientific_reader", "jsonschema.exceptions",
     ("ValidationError",)),
    ("mas_installed_product.first_wall_method_producer_inner_validator", "jsonschema",
     ("Draft202012Validator",)),
    ("docs.framework.verify_formal_static_material_release", "jsonschema",
     ("Draft202012Validator",)),
)
EXTERNAL_RUNTIME_DELIVERY_STATE = "EXACT_JSONSCHEMA_RUNTIME_PRELOAD_AND_INSTALLATION_NOT_DELIVERED_BY_THIS_SOURCE"

# Owning Source selection: 54 exact nonself Source rows plus the external
# original manifest member for this loader. Two fixed standard namespaces are
# not Source rows. The control_state/canonical pair completes its genuine
# initialization before whole Source/parent/reexport checks. This engineering
# selection grants no actor, Store, Root acceptance or scientific capability.
# Root's protected supplier remains a distinct external role; no self hash.
_SOURCE_ROWS = (
    ('mas_installed_product', 'mas_installed_product/__init__.py', 86, '00448671ec3a8571f2c174c64a5b61e273edeed30632b1942256de086e7fb5c8'),
    ('mas_installed_product.backend', 'mas_installed_product/backend/__init__.py', 86, '8f9f0c230646ef16cd8c8a4fba4a90b28ec0ea11421b372b6ac6a8f3cb2d317a'),
    ('mas_installed_product.core', 'mas_installed_product/core/__init__.py', 80, '6e6211c9b9256d9fcaa95b96e9d58993d15f5d1f4ad83a52ea7f6a8bc85ee2b5'),
    ('mas_installed_product.installed_original_file_custody', 'mas_installed_product/installed_original_file_custody.py', 102001, '618f67cadd97b8e372e48b1e487ee202f0c490788a3333b235bbfda709944633'),
    ('mas_installed_product.installed_package_closure', 'mas_installed_product/installed_package_closure.py', 123255, '61914460878556bf1041d41b9ac164386e6be310b66a31b69de326dccf872dc7'),
    ('mas_installed_product.local_application_authentication_r2', 'mas_installed_product/local_application_authentication_r2.py', 18203, 'ea03f4855cdec8afce532079e6eea7e331e54b0dce9184b965cd8dbd085469cb'),
    ('mas_installed_product.local_original_phase_inputs', 'mas_installed_product/local_original_phase_inputs.py', 38641, 'fe8743d6fe11b01aedd290f892f98817db7008e2cd64c0f1eab513a17312211a'),
    ('mas_installed_product.local_original_phase_boundary', 'mas_installed_product/local_original_phase_boundary.py', 10683, 'b89c6c14e2f66c687a163033ee766ce5679a2d1bfec05269ae795e1ac51cef3b'),
    ('mas_installed_product.local_entry', 'mas_installed_product/local_entry.py', 174965, '6cf87b32adc0c7df9743c2467073471094a65b80928922d7f495a07cd112d379'),
    ('mas_installed_product.local_owning_acceptance_verifier', 'mas_installed_product/local_owning_acceptance_verifier.py', 131049, '9f9839efbe87737d8dde04202a68665bb8daa5fba98fb5cf51e04318c724a417'),
    ('mas_installed_product.backend.application', 'mas_installed_product/backend/application.py', 78555, '76d4059e24b57daaf99c4572bd56187a2c6a12d39c27c8f37e408f8ed00aa743'),
    ('mas_installed_product.backend.reviewed_material_store', 'mas_installed_product/backend/reviewed_material_store.py', 24176, 'db13bad51d1a3fa86e51a2305cdffebc996584e706fa902089f0dac699f8b48d'),
    ('mas_installed_product.backend.first_wall_producer', 'mas_installed_product/backend/first_wall_producer.py', 38580, 'fbb89ac62fd1b5ff6e25b60675cbdc2b9e958c46ffa19982fc2e274177d3dff1'),
    ('mas_installed_product.backend.selected_env_calculation', 'mas_installed_product/backend/selected_env_calculation.py', 16917, 'b5ad6c575411c335ab370c4241ea772dc399987d0b38e4a79ce4918c1ffc2e59'),
    ('mas_installed_product.backend.mode_release_custody', 'mas_installed_product/backend/mode_release_custody.py', 14245, '8df2065b6de88410af1f88a85ab1ef5202a8adb1ce777cccbb26f200e93801d6'),
    ('mas_installed_product.backend.first_wall_request_candidate', 'mas_installed_product/backend/first_wall_request_candidate.py', 7419, '31a831251892f4751beceb047700ccb95a30d95d3f854c5618e3c3d54e7a81ed'),
    ('mas_installed_product.backend.first_wall_scientific_packet_consumer', 'mas_installed_product/backend/first_wall_scientific_packet_consumer.py', 11473, 'b9beb353c02fcd9b3b2a2aed3c993183b57cd42988078a797d95adbe90975de6'),
    ('mas_installed_product.backend.first_wall_application', 'mas_installed_product/backend/first_wall_application.py', 14158, 'c83206bdfd983648a61d99caa0ef09e744f3a44980f5c753ac4ec9602ca2077b'),
    ('mas_installed_product.backend.first_wall_original_binding', 'mas_installed_product/backend/first_wall_original_binding.py', 7746, 'e018f94e723ef63b19002f8e618f301970ab1964d49fb538ae182bf96cc23903'),
    ('mas_installed_product.backend.first_wall_owner_branch_body', 'mas_installed_product/backend/first_wall_owner_branch_body.py', 22232, 'aa29d0d6ee65c37ade2ad2948ed726581953bb28fd327b00164ff9dfb7f10d98'),
    ('mas_installed_product.backend.path_a', 'mas_installed_product/backend/path_a.py', 17260, 'aae5ab02f66d7609cbd101c56c2325031fa4b04d56b0573371fe203176a0c472'),
    ('mas_installed_product.backend.assessment_receipt_chain', 'mas_installed_product/backend/assessment_receipt_chain.py', 13464, '8dc7bb41f07e2035d5aadaff7ea00e7d3fcc01cf1aa2acbf3534b4c14639a059'),
    ('mas_installed_product.backend.candidate_semantics', 'mas_installed_product/backend/candidate_semantics.py', 1469, '7e5385519ad70b01742543c563d84084d0d40a9024ce9ff9cb49fe39365f1347'),
    ('mas_installed_product.backend.path_a_assessment_store', 'mas_installed_product/backend/path_a_assessment_store.py', 10931, '1722721b3d2a1c5e58d363d11e1e6b1ebff3a872fa342e8db00423a18a81b7f7'),
    ('mas_installed_product.backend.production_custody', 'mas_installed_product/backend/production_custody.py', 9761, '614d889790f4fbc8f6129407ef6e4865cd6f09b6c254a80d856e8f554a6a306e'),
    ('mas_installed_product.core.area_fixed_spec', 'mas_installed_product/core/area_fixed_spec.py', 19079, '42294125fc72a22ad3034d8ac1050684f51c4fb63f49ac325181cd18cdc6f185'),
    ('mas_installed_product.backend.seven_v1_3.store', 'mas_installed_product/backend/seven_v1_3/store.py', 10256, 'dcb8364b610d075ae0760e398d0d0610a22e4da6af250525fdc682350961cd94'),
    ('mas_installed_product.backend.seven_v1_3.preimage', 'mas_installed_product/backend/seven_v1_3/preimage.py', 5494, 'cb8332b96a9b7676f135101a7a3ea85edefc3d4623abdbdd2c1b6b8498006d7f'),
    ('mas_installed_product.backend.first_wall_scientific_input_candidate', 'mas_installed_product/backend/first_wall_scientific_input_candidate.py', 22120, 'ff8c934f1cce30e23ed4ad6c1417da4376c3169ae4f8b6d13e5304d5acfe41f6'),
    ('mas_installed_product.backend.col_adopted_report', 'mas_installed_product/backend/col_adopted_report.py', 9526, '0e03fbd2e1b1976af198baf968c361af444ca044cacd87c46d4fc957ade33074'),
    ('mas_installed_product.core.path_b_event_allocation', 'mas_installed_product/core/path_b_event_allocation.py', 9223, 'b0a4200bbd9d94a740bd921ae7a7535266a1015f07b30a6dad26e78aa808d458'),
    ('mas_installed_product.backend.candidate_semantics_core', 'mas_installed_product/backend/candidate_semantics_core.py', 3569, '12f5f8a4fef46ce2f3971992fa4fb5e0946efaca389cfcb730f8decef797cb2e'),
    ('mas_installed_product.core.foundation_flooring_successor', 'mas_installed_product/core/foundation_flooring_successor.py', 6795, '484239b885d443595f6b1cefe985ea802199a42d2646eca3b0edb9017c482e51'),
    ('mas_installed_product.backend.path_a_assessment', 'mas_installed_product/backend/path_a_assessment.py', 32726, '30d1751283191fe6748ef3a1c8b862f9fe24a039591d05ec595e3ba19ebc60d8'),
    ('mas_installed_product.backend.seven_v1_3', 'mas_installed_product/backend/seven_v1_3/__init__.py', 86, 'e20f84bea75e9c5c68d4f36ee546a97b4fc940291baca3ad1d5052005c3a9400'),
    ('mas_installed_product.backend.material_scientific_reader', 'mas_installed_product/backend/material_scientific_reader.py', 57796, '3bf4fced5087eadd511a53e0d3c397edef73cc6fcc33798bdabb88c575d3086e'),
    ('mas_installed_product.backend.scientific_intake', 'mas_installed_product/backend/scientific_intake.py', 23736, 'e9a9239e2a45eb8ffd0dbc5029b862e443847c2d94cbb8b0160399aaf100bc19'),
    ('mas_installed_product.backend.scientific_path_token_mapper', 'mas_installed_product/backend/scientific_path_token_mapper.py', 2281, '9493894c001a02ec657e3f157e4d7a122a72d41f380e6f7fd9bbff94db9f9595'),
    ('mas_installed_product.backend.env_r3_quantity_adapter', 'mas_installed_product/backend/env_r3_quantity_adapter.py', 16128, 'd60d3747064718896e034221fcac62b5cf4bee1b950ee383453ec73d15921db1'),
    ('mas_installed_product.local_offline_protocol_codec_source_proposed', 'mas_installed_product/local_offline_protocol_codec_source_proposed.py', 16811, '7321f60d3f5de8adb0e17958dd25d3f080ce22e3f3a8a1bb2468e1067270daec'),
    ('mas_installed_product.local_offline_trust_provisioner_source_proposed', 'mas_installed_product/local_offline_trust_provisioner_source_proposed.py', 55302, '2a050ddd8d6beec0365c8e3be4664012d6c9b423b2bf4d0387acef0e44a63834'),
    ('mas_installed_product.local_original_credential_custodian', 'mas_installed_product/local_original_credential_custodian.py', 27875, 'bdc1a25a90ea580552bbf20173251cffb7878db645ba6ec4900ddf308c34cb16'),
    ('mas_installed_product.local_original_independent_custodian_intake', 'mas_installed_product/local_original_independent_custodian_intake.py', 28842, '81954f83dbb35a59cd1be97cf861ae096b76aedd0061bff18a235b122655ff0f'),
    ('mas_installed_product.local_original_independent_custodian_input_producer', 'mas_installed_product/local_original_independent_custodian_input_producer.py', 22671, 'f2de7403810720bedf2f0b05651ac3fcc21e7f399409e729a5bb8e4eefc5abcc'),
    ('mas_installed_product.local_original_store_continuity', 'mas_installed_product/local_original_store_continuity.py', 27557, '145d96f4a585a19e5c0c6a959e7a5ca5879a046fe2706a9ae26048f3182e7c78'),
    ('mas_installed_product.first_wall_method_producer_inner_validator', 'mas_installed_product/first_wall_method_producer_inner_validator.py', 9801, 'f1d261948354162ff5f683fd3526cebb80256ab7c300288cc242ba0b56c4a764'),
    ('mas_source_c_static_consumer', 'mas_source_c_static_consumer/__init__.py', 90, '4c770b06aedf5b396af560387ff5eb4e6a9fa5070541eb09767ea5eee7d209c2'),
    ('mas_source_c_static_consumer.source_c_static_material_source_profile_selection', 'mas_source_c_static_consumer/source_c_static_material_source_profile_selection.py', 31993, '5f01f09b5392eb39a833cf27837226f2e2f56f042a64407c009e516f84acb986'),
    ('mas_source_c_static_consumer.source_c_static_material_release_adapter', 'mas_source_c_static_consumer/source_c_static_material_release_adapter.py', 5998, '3145888463533c44f4772bb701a48364b5fe55c6746123e280abf081b734e7ce'),
    ('docs.framework.verify_formal_static_material_release', 'mas_source_c_static_consumer/root_source_family_copy_r1/docs/framework/verify_formal_static_material_release.py', 47328, '80eaa661110f89958841e0adbd178f99666b05d0d9b94a2acc4f0304f19629c2'),
    ('docs.framework.control_state.canonical', 'mas_source_c_static_consumer/root_source_family_copy_r1/docs/framework/control_state/canonical.py', 1846, 'b4b9efc13246bcd12b61334c6c264d7f3516867af52541fc10f4b9ea11e4de0d'),
    ('docs.framework.control_state', 'mas_source_c_static_consumer/root_source_family_copy_r1/docs/framework/control_state/__init__.py', 218, '05e9eefca374e7753ee6ea84bdc6e2959bfb03843a596315aa16f7672cce40a2'),
    ('mas_installed_product.local_original_store_checkpoint', 'mas_installed_product/local_original_store_checkpoint.py', 46386, '9fb1d883b6222728c29895df253f1b16f3d703f2b71e0b7cadbbd034832fac4f'),
    ('mas_installed_product.local_original_store_readonly_inventory', 'mas_installed_product/local_original_store_readonly_inventory.py', 6593, '870f1a755b4241e4c55d2fa6193f6c06bd883e1c3de5c0e4f3749d59eb603575'),
)
_FIXED_NAMESPACE_ANCHORS = (
    ("docs", "docs.framework.control_state", 3),
    ("docs.framework", "docs.framework.control_state", 2),
)
_SOURCE_C_INITIALIZATION_FAMILY = (
    "docs.framework.control_state", "docs.framework.control_state.canonical")
_IMPORT_EDGES = (
    ('mas_installed_product.installed_original_file_custody', 'mas_installed_product.installed_package_closure', True, 1082),
    ('mas_installed_product.installed_package_closure', 'mas_installed_product.installed_original_file_custody', False, 25),
    ('mas_installed_product.local_application_authentication_r2', 'mas_installed_product.installed_package_closure', False, 12),
    ('mas_installed_product.local_original_phase_inputs', 'mas_installed_product.installed_package_closure', False, 15),
    ('mas_installed_product.local_original_phase_inputs', 'mas_installed_product', False, 16),
    ('mas_installed_product.local_original_phase_inputs', 'mas_installed_product.local_application_authentication_r2', False, 16),
    ('mas_installed_product.local_original_phase_boundary', 'mas_installed_product', False, 12),
    ('mas_installed_product.local_original_phase_boundary', 'mas_installed_product.local_application_authentication_r2', False, 12),
    ('mas_installed_product.local_original_phase_boundary', 'mas_installed_product', False, 13),
    ('mas_installed_product.local_original_phase_boundary', 'mas_installed_product.local_original_phase_inputs', False, 13),
    ('mas_installed_product.local_entry', 'mas_installed_product.installed_package_closure', False, 16),
    ('mas_installed_product.local_entry', 'mas_installed_product', False, 17),
    ('mas_installed_product.local_entry', 'mas_installed_product.local_application_authentication_r2', False, 17),
    ('mas_installed_product.local_entry', 'mas_installed_product', False, 18),
    ('mas_installed_product.local_entry', 'mas_installed_product.local_original_phase_inputs', False, 18),
    ('mas_installed_product.local_entry', 'mas_installed_product', False, 19),
    ('mas_installed_product.local_entry', 'mas_installed_product.local_original_phase_boundary', False, 19),
    ('mas_installed_product.local_entry', 'mas_installed_product.backend.application', True, 2643),
    ('mas_installed_product.local_entry', 'mas_installed_product.backend.application', True, 2784),
    ('mas_installed_product.local_owning_acceptance_verifier', 'mas_installed_product.installed_package_closure', False, 13),
    ('mas_installed_product.backend.application', 'mas_installed_product.backend.path_a', False, 15),
    ('mas_installed_product.backend.application', 'mas_installed_product.local_entry', True, 45),
    ('mas_installed_product.backend.application', 'mas_installed_product.backend.production_custody', True, 76),
    ('mas_installed_product.backend.application', 'mas_installed_product.local_entry', True, 92),
    ('mas_installed_product.backend.application', 'mas_installed_product.local_entry', True, 102),
    ('mas_installed_product.backend.application', 'mas_installed_product.backend.reviewed_material_store', True, 144),
    ('mas_installed_product.backend.application', 'mas_installed_product.local_entry', True, 146),
    ('mas_installed_product.backend.application', 'mas_installed_product.backend.seven_v1_3.store', True, 149),
    ('mas_installed_product.backend.application', 'mas_installed_product.local_entry', True, 158),
    ('mas_installed_product.backend.application', 'mas_installed_product.backend.production_custody', True, 237),
    ('mas_installed_product.backend.application', 'mas_installed_product.local_entry', True, 462),
    ('mas_installed_product.backend.application', 'mas_installed_product.local_entry', True, 530),
    ('mas_installed_product.backend.application', 'mas_installed_product.backend.production_custody', True, 539),
    ('mas_installed_product.backend.application', 'mas_installed_product.backend.path_a_assessment_store', True, 582),
    ('mas_installed_product.backend.application', 'mas_installed_product.backend.reviewed_material_store', True, 583),
    ('mas_installed_product.backend.application', 'mas_installed_product.backend.seven_v1_3.store', True, 584),
    ('mas_installed_product.backend.application', 'mas_installed_product.local_entry', True, 664),
    ('mas_installed_product.backend.application', 'mas_installed_product.backend.candidate_semantics', True, 758),
    ('mas_installed_product.backend.application', 'mas_installed_product.backend.candidate_semantics', True, 848),
    ('mas_installed_product.backend.application', 'mas_installed_product.backend.path_a_assessment_store', True, 917),
    ('mas_installed_product.backend.application', 'mas_installed_product.backend.reviewed_material_store', True, 941),
    ('mas_installed_product.backend.application', 'mas_installed_product.local_entry', True, 967),
    ('mas_installed_product.backend.application', 'mas_installed_product.core.area_fixed_spec', True, 1047),
    ('mas_installed_product.backend.application', 'mas_installed_product.local_entry', True, 1136),
    ('mas_installed_product.backend.application', 'mas_installed_product.local_entry', True, 1293),
    ('mas_installed_product.backend.application', 'mas_installed_product.local_entry', True, 1310),
    ('mas_installed_product.backend.reviewed_material_store', 'mas_installed_product.core.area_fixed_spec', False, 6),
    ('mas_installed_product.backend.reviewed_material_store', 'mas_installed_product.backend.assessment_receipt_chain', False, 7),
    ('mas_installed_product.backend.reviewed_material_store', 'mas_installed_product.backend.application', True, 16),
    ('mas_installed_product.backend.first_wall_producer', 'mas_installed_product.local_entry', False, 18),
    ('mas_installed_product.backend.first_wall_producer', 'mas_installed_product.installed_package_closure', False, 19),
    ('mas_installed_product.backend.first_wall_producer', 'mas_installed_product.local_original_phase_inputs', False, 20),
    ('mas_installed_product.backend.first_wall_producer', 'mas_installed_product.backend.first_wall_original_binding', False, 21),
    ('mas_installed_product.backend.first_wall_producer', 'mas_installed_product.backend.first_wall_owner_branch_body', False, 22),
    ('mas_installed_product.backend.first_wall_producer', 'mas_installed_product.backend.material_scientific_reader', False, 23),
    ('mas_installed_product.backend.first_wall_producer', 'mas_installed_product.backend.scientific_intake', False, 24),
    ('mas_installed_product.backend.first_wall_producer', 'mas_installed_product.backend.env_r3_quantity_adapter', False, 28),
    ('mas_installed_product.backend.first_wall_producer', 'mas_installed_product.backend.selected_env_calculation', False, 29),
    ('mas_installed_product.backend.first_wall_scientific_packet_consumer', 'mas_installed_product.local_entry', False, 14),
    ('mas_installed_product.backend.first_wall_scientific_packet_consumer', 'mas_installed_product.backend.first_wall_original_binding', False, 15),
    ('mas_installed_product.backend.first_wall_scientific_packet_consumer', 'mas_installed_product.backend.scientific_intake', True, 215),
    ('mas_installed_product.backend.first_wall_application', 'mas_installed_product.local_entry', False, 11),
    ('mas_installed_product.backend.first_wall_original_binding', 'mas_installed_product.local_entry', False, 9),
    ('mas_installed_product.backend.first_wall_owner_branch_body', 'mas_installed_product.backend.first_wall_original_binding', False, 12),
    ('mas_installed_product.backend.first_wall_owner_branch_body', 'mas_installed_product.backend.first_wall_request_candidate', False, 13),
    ('mas_installed_product.backend.path_a', 'mas_installed_product.backend.candidate_semantics', True, 47),
    ('mas_installed_product.backend.assessment_receipt_chain', 'mas_installed_product.core.area_fixed_spec', False, 13),
    ('mas_installed_product.backend.assessment_receipt_chain', 'mas_installed_product.backend.col_adopted_report', False, 14),
    ('mas_installed_product.backend.assessment_receipt_chain', 'mas_installed_product.core.path_b_event_allocation', True, 194),
    ('mas_installed_product.backend.candidate_semantics', 'mas_installed_product.backend.path_a', False, 3),
    ('mas_installed_product.backend.candidate_semantics', 'mas_installed_product.backend.candidate_semantics_core', False, 4),
    ('mas_installed_product.backend.candidate_semantics', 'mas_installed_product.core.foundation_flooring_successor', True, 23),
    ('mas_installed_product.backend.path_a_assessment_store', 'mas_installed_product.backend.path_a_assessment', False, 2),
    ('mas_installed_product.backend.path_a_assessment_store', 'mas_installed_product.backend.application', True, 9),
    ('mas_installed_product.backend.seven_v1_3.store', 'mas_installed_product.core.area_fixed_spec', False, 6),
    ('mas_installed_product.backend.seven_v1_3.store', 'mas_installed_product.backend.assessment_receipt_chain', False, 7),
    ('mas_installed_product.backend.seven_v1_3.store', 'mas_installed_product.backend.seven_v1_3.preimage', False, 9),
    ('mas_installed_product.backend.seven_v1_3.store', 'mas_installed_product.backend.application', True, 22),
    ('mas_installed_product.backend.col_adopted_report', 'mas_installed_product.core.area_fixed_spec', False, 8),
    ('mas_installed_product.core.path_b_event_allocation', 'mas_installed_product.core.area_fixed_spec', False, 11),
    ('mas_installed_product.backend.path_a_assessment', 'mas_installed_product.core', False, 12),
    ('mas_installed_product.backend.path_a_assessment', 'mas_installed_product.core.area_fixed_spec', False, 12),
    ('mas_installed_product.backend.material_scientific_reader', 'mas_installed_product.backend.scientific_path_token_mapper', False, 18),
    ('mas_installed_product.backend.scientific_intake', 'mas_installed_product.backend.first_wall_request_candidate', False, 11),
    ('mas_installed_product.backend.scientific_intake', 'mas_installed_product.backend.material_scientific_reader', False, 12),
    ('mas_installed_product.local_offline_trust_provisioner_source_proposed', 'mas_installed_product', False, 11),
    ('mas_installed_product.local_offline_trust_provisioner_source_proposed', 'mas_installed_product.local_offline_protocol_codec_source_proposed', False, 11),
    ('mas_installed_product.local_offline_trust_provisioner_source_proposed', 'mas_installed_product', False, 273),
    ('mas_installed_product.local_offline_trust_provisioner_source_proposed', 'mas_installed_product.installed_package_closure', False, 273),
    ('mas_installed_product.local_original_credential_custodian', 'mas_installed_product', False, 12),
    ('mas_installed_product.local_original_credential_custodian', 'mas_installed_product.installed_package_closure', False, 12),
    ('mas_installed_product.local_original_credential_custodian', 'mas_installed_product', False, 13),
    ('mas_installed_product.local_original_credential_custodian', 'mas_installed_product.local_offline_protocol_codec_source_proposed', False, 13),
    ('mas_installed_product.local_original_independent_custodian_intake', 'mas_installed_product', False, 10),
    ('mas_installed_product.local_original_independent_custodian_intake', 'mas_installed_product.installed_package_closure', False, 10),
    ('mas_installed_product.local_original_independent_custodian_intake', 'mas_installed_product', False, 11),
    ('mas_installed_product.local_original_independent_custodian_intake', 'mas_installed_product.local_offline_protocol_codec_source_proposed', False, 11),
    ('mas_installed_product.local_original_independent_custodian_input_producer', 'mas_installed_product', False, 13),
    ('mas_installed_product.local_original_independent_custodian_input_producer', 'mas_installed_product.installed_package_closure', False, 13),
    ('mas_installed_product.local_original_independent_custodian_input_producer', 'mas_installed_product', False, 14),
    ('mas_installed_product.local_original_independent_custodian_input_producer', 'mas_installed_product.local_offline_protocol_codec_source_proposed', False, 14),
    ('mas_installed_product.installed_source_loader', 'mas_installed_product', False, 21),
    ('mas_installed_product.installed_source_loader', 'mas_installed_product.installed_package_closure', False, 21),
    ('mas_installed_product.installed_source_loader', 'mas_installed_product.installed_package_closure', False, 22),
    ('mas_installed_product.installed_source_loader', 'mas_installed_product.installed_original_file_custody', False, 23),
    ('mas_installed_product.local_original_store_continuity', 'mas_installed_product', False, 14),
    ('mas_installed_product.local_original_store_continuity', 'mas_installed_product.installed_package_closure', False, 14),
    ('mas_installed_product.local_original_store_continuity', 'mas_installed_product', False, 15),
    ('mas_installed_product.local_original_store_continuity', 'mas_installed_product.local_owning_acceptance_verifier', False, 15),
    ('mas_installed_product.local_original_store_continuity', 'mas_installed_product', False, 16),
    ('mas_installed_product.local_original_store_continuity', 'mas_installed_product.local_entry', False, 16),
    ('mas_source_c_static_consumer.source_c_static_material_release_adapter', 'mas_source_c_static_consumer.source_c_static_material_source_profile_selection', False, 10),
    ('docs.framework.verify_formal_static_material_release', 'docs.framework.control_state.canonical', False, 30),
    ('docs.framework.control_state', 'docs.framework.control_state.canonical', False, 3),
)
_FORBIDDEN_AUDIT_EVENTS = frozenset((
    "open", "os.open", "os.mkdir", "os.rmdir", "os.remove", "os.rename",
    "os.replace", "os.link", "os.symlink", "os.chmod", "os.truncate",
    "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn",
    "socket.__new__", "socket.connect", "socket.bind",
    "sqlite3.connect", "sqlite3.connect/handle", "ctypes.dlopen", "ctypes.dlsym",
))

class LocalSourceLoadRefusal(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

class LocalSourceLoadUnavailable(LocalSourceLoadRefusal):
    pass

def _need(condition, code):
    if not condition:
        raise LocalSourceLoadRefusal(code)

def _missing(condition, code):
    if not condition:
        raise LocalSourceLoadUnavailable(code)

def _path(value):
    _need(type(value) is str and ntpath.isabs(value),
          "LOCAL_LOADER_ABSOLUTE_PHYSICAL_ORIGIN_REQUIRED")
    return ntpath.normcase(ntpath.normpath(value))

def _pin(raw):
    _need(type(raw) is bytes, "LOCAL_LOADER_ORIGINAL_BYTES_REQUIRED")
    return (len(raw), hashlib.sha256(raw).hexdigest())

def _members(original_custody):
    _need(type(original_custody) is LocalClosureCustody,
          "LOCAL_LOADER_GENUINE_CLOSURE_CUSTODY_REQUIRED")
    parsed = original_custody.parsed
    _need(type(parsed) is ParsedLocalClosure,
          "LOCAL_LOADER_GENUINE_PARSED_CLOSURE_REQUIRED")
    data = parsed.data
    _need(data["closure_kind"] == "installed_application" and
          data["permitted_use"] == "source_engineering_only" and
          (data["profile"]["id"], data["profile"]["version"]) == ENGINEERING_PROFILE,
          "LOCAL_LOADER_SOURCE_ENGINEERING_PROFILE_REQUIRED")
    _need(all(data["no_grants"][key] is False for key in NO_GRANTS),
          "LOCAL_LOADER_NO_GRANTS_REQUIRED")
    original_custody.replay()
    by_relative = {}
    for row in data["members"]:
        if row["classification"] == "installed_source":
            _need(row["relative_path"] not in by_relative,
                  "LOCAL_LOADER_DUPLICATE_SOURCE_SELECTION")
            by_relative[row["relative_path"]] = row
    expected = {row[1] for row in _SOURCE_ROWS} | {OWN_RELATIVE_PATH}
    _need(set(by_relative) == expected,
          "LOCAL_LOADER_EXACT_SOURCE_MEMBER_SET_REQUIRED")
    selected = {}
    for name, relative, byte_count, raw_sha in _SOURCE_ROWS:
        safe_relative_path(relative)
        row = by_relative[relative]
        raw = original_custody.member_raw(row["member_id"])
        _need(type(byte_count) is int and byte_count > 0 and
              (row["bytes"], row["sha256"]) == (byte_count, raw_sha) and
              _pin(raw) == (byte_count, raw_sha),
              "LOCAL_LOADER_FIXED_SOURCE_RAW_PIN_JOIN")
        physical = original_custody.member_selection(row["member_id"])
        _need(physical["classification"] == "installed_source" and
              physical["relative_path"] == relative,
              "LOCAL_LOADER_SOURCE_PHYSICAL_SELECTION_JOIN")
        selected[name] = (row, physical, raw)
    own = by_relative[OWN_RELATIVE_PATH]
    own_raw = original_custody.member_raw(own["member_id"])
    _need(_pin(own_raw) == (own["bytes"], own["sha256"]),
          "LOCAL_LOADER_OWN_ACTUAL_MEMBER_RAW_JOIN")
    own_physical = original_custody.member_selection(own["member_id"])
    _need(own_physical["classification"] == "installed_source" and
          own_physical["relative_path"] == OWN_RELATIVE_PATH,
          "LOCAL_LOADER_OWN_PHYSICAL_SELECTION_JOIN")
    selected[OWN_MODULE] = (own, own_physical, own_raw)
    allowed_modules = set(selected) | {row[0] for row in _FIXED_NAMESPACE_ANCHORS}
    for key in tuple(sys.modules):
        _need(type(key) is str, "LOCAL_LOADER_MODULE_REGISTRY_PRIMITIVE_KEYS")
        local_name = (key == "mas_installed_product" or
                      key.startswith("mas_installed_product.") or
                      key == "mas_source_c_static_consumer" or
                      key.startswith("mas_source_c_static_consumer.") or
                      key == "docs" or key.startswith("docs."))
        _need(not local_name or key in allowed_modules,
              "LOCAL_LOADER_UNSELECTED_BUSINESS_MODULE_ALREADY_PRESENT")
    return selected

def _catalog_value_state(value, source_module):
    """Retain accepted fixed Source-owned semantics, without calling that catalog."""
    kind = type(value)
    if kind in (type(None), bool, int, float, str, bytes):
        return ("scalar", kind, value)
    if kind in (tuple, list):
        return ("sequence", kind, value, tuple(_catalog_value_state(x, source_module) for x in value))
    if kind in (dict, MappingProxyType):
        _need(all(type(key) is str for key in value),
              "LOCAL_LOADER_CATALOG_SEMANTIC_KEYS_REQUIRED")
        return ("mapping", kind, value,
                tuple((key, _catalog_value_state(item, source_module)) for key, item in value.items()))
    if kind in (set, frozenset):
        _need(all(type(item) is str for item in value),
              "LOCAL_LOADER_CATALOG_SEMANTIC_SET_REQUIRED")
        return ("set", kind, value, frozenset(value))
    if kind is FunctionType and value.__globals__ is vars(source_module):
        return ("function", value, value.__code__, value.__globals__,
                _catalog_value_state(value.__defaults__, source_module),
                _catalog_value_state(value.__kwdefaults__, source_module), value.__closure__)
    if kind is type and value.__module__ == vars(source_module)["__name__"]:
        return ("class", value, type(value), value.__bases__,
                tuple((key, _catalog_value_state(item, source_module)) for key, item in vars(value).items()))
    if kind in (staticmethod, classmethod):
        return ("method", kind, value, _catalog_value_state(value.__func__, source_module))
    if kind is property:
        return ("property", value, _catalog_value_state(value.fget, source_module),
                _catalog_value_state(value.fset, source_module), _catalog_value_state(value.fdel, source_module))
    # Imported runtime objects and generated opaque metadata remain original
    # references. Their independent runtime qualification is not supplied here.
    return ("reference", value)

def _catalog_value_same(state, value):
    tag = state[0]
    if tag == "scalar":
        return type(value) is state[1] and value == state[2]
    if tag == "reference":
        return value is state[1]
    if tag == "sequence":
        return (type(value) is state[1] and value is state[2] and
                len(value) == len(state[3]) and
                all(_catalog_value_same(old, item) for old, item in zip(state[3], value)))
    if tag == "mapping":
        return (type(value) is state[1] and value is state[2] and
                all(type(key) is str for key in value) and
                tuple(value) == tuple(key for key, _ in state[3]) and
                all(_catalog_value_same(old, value[key]) for key, old in state[3]))
    if tag == "set":
        return (type(value) is state[1] and value is state[2] and
                all(type(item) is str for item in value) and value == state[3])
    if tag == "function":
        return (value is state[1] and type(value) is FunctionType and
                value.__code__ is state[2] and value.__globals__ is state[3] and
                _catalog_value_same(state[4], value.__defaults__) and
                _catalog_value_same(state[5], value.__kwdefaults__) and
                value.__closure__ is state[6])
    if tag == "class":
        return (value is state[1] and type(value) is state[2] and
                len(value.__bases__) == len(state[3]) and
                all(a is b for a, b in zip(value.__bases__, state[3])) and
                tuple(vars(value)) == tuple(key for key, _ in state[4]) and
                all(_catalog_value_same(old, vars(value)[key]) for key, old in state[4]))
    if tag == "method":
        return (type(value) is state[1] and value is state[2] and
                _catalog_value_same(state[3], value.__func__))
    if tag == "property":
        return (type(value) is property and value is state[1] and
                _catalog_value_same(state[2], value.fget) and
                _catalog_value_same(state[3], value.fset) and
                _catalog_value_same(state[4], value.fdel))
    return False

def _delegate_module_state(module, mutable_names):
    namespace = vars(module)
    _need(type(mutable_names) is tuple and
          (namespace.get("__name__"), mutable_names) in (
              ("mas_installed_product.installed_package_closure", ("_BINDINGS",)),
              ("mas_installed_product.installed_original_file_custody",
               ("_FAILURES", "_NATIVE_BINDINGS_V1"))) and
          namespace.get("LOCAL_MUTABLE_STATE_NAMES") == mutable_names and
          all(type(namespace.get(name)) is dict for name in mutable_names),
          "LOCAL_LOADER_FIXED_DELEGATE_CACHE_REQUIRED")
    return (module, tuple((key, ("reference", value) if key in mutable_names else
            _catalog_value_state(value, module))
            for key, value in namespace.items() if not key.startswith("__")))

def _catalog_guard_binding():
    _need(type(_catalog) is ModuleType and
          sys.modules.get("mas_installed_product.installed_package_closure") is _catalog,
          "LOCAL_LOADER_GENUINE_CATALOG_MODULE_REQUIRED")
    physical = sys.modules.get("mas_installed_product.installed_original_file_custody")
    _need(type(physical) is ModuleType and type(safe_relative_path) is FunctionType and
          safe_relative_path is vars(physical).get("safe_relative_path") and
          safe_relative_path.__globals__ is vars(physical) and
          LocalClosureCustody is vars(_catalog).get("LocalClosureCustody") and
          ParsedLocalClosure is vars(_catalog).get("ParsedLocalClosure"),
          "LOCAL_LOADER_ORIGINAL_PHYSICAL_DELEGATE_REQUIRED")
    guard = vars(_catalog).get("assert_installed_source_exports")
    _need(type(guard) is FunctionType and guard.__globals__ is vars(_catalog) and
          guard.__module__ == "mas_installed_product.installed_package_closure",
          "LOCAL_LOADER_ORIGINAL_CATALOG_EXPORT_REQUIRED")
    # The held bootstrap first authenticates both original Sources/exports.
    # This finite retention is not authentication, native or runtime admission.
    return (_catalog, guard,
            (_delegate_module_state(_catalog, ("_BINDINGS",)),
             _delegate_module_state(physical, ("_FAILURES", "_NATIVE_BINDINGS_V1"))),
            safe_relative_path, LocalClosureCustody, ParsedLocalClosure)

def _catalog_guard_same(binding):
    _need(type(binding) is tuple and len(binding) == 6 and
          _catalog is binding[0] and type(_catalog) is ModuleType and
          sys.modules.get("mas_installed_product.installed_package_closure") is _catalog and
          safe_relative_path is binding[3] and LocalClosureCustody is binding[4] and
          ParsedLocalClosure is binding[5],
          "LOCAL_LOADER_ORIGINAL_DELEGATE_REFERENCE_DRIFT")
    for module, rows in binding[2]:
        _need(type(module) is ModuleType and
              sys.modules.get(vars(module).get("__name__")) is module,
              "LOCAL_LOADER_ORIGINAL_DELEGATE_MODULE_DRIFT")
        namespace = vars(module)
        _need(tuple(key for key in namespace if not key.startswith("__")) ==
              tuple(key for key, _ in rows) and
              all(_catalog_value_same(old, namespace[key]) for key, old in rows),
              "LOCAL_LOADER_RETAINED_DELEGATE_CODE_SEMANTICS_DRIFT")
    _need(vars(_catalog).get("assert_installed_source_exports") is binding[1],
          "LOCAL_LOADER_RETAINED_CATALOG_FUNCTION_DRIFT")
    return binding[1]

def _namespace_origin(selected, name):
    _need(type(name) is str, "LOCAL_LOADER_FIXED_NAMESPACE_REQUIRED")
    fixed = tuple(row for row in _FIXED_NAMESPACE_ANCHORS if row[0] == name)
    _need(len(fixed) == 1, "LOCAL_LOADER_FIXED_NAMESPACE_REQUIRED")
    _, anchor, ascents = fixed[0]
    _need(anchor in selected, "LOCAL_LOADER_NAMESPACE_SOURCE_ANCHOR_REQUIRED")
    path = selected[anchor][1]["physical_pin"]["path"]
    for _ in range(ascents):
        path = ntpath.dirname(path)
    return path

def _namespace_guard(original_custody, selected, name, module, catalog_binding):
    _need(type(name) is str and type(module) is ModuleType and
          sys.modules.get(name) is module,
          "LOCAL_LOADER_GENUINE_NAMESPACE_IDENTITY_REQUIRED")
    _catalog_guard_same(catalog_binding)
    function = vars(_catalog).get("_fixed_namespace_parent")
    _need(type(function) is FunctionType and function.__globals__ is vars(_catalog),
          "LOCAL_LOADER_FIXED_CATALOG_NAMESPACE_FUNCTION_REQUIRED")
    expected = _namespace_origin(selected, name)
    values = vars(module)
    spec, loader = values.get("__spec__"), values.get("__loader__")
    _need(type(spec) is importlib.machinery.ModuleSpec and
          type(loader) is importlib.machinery.NamespaceLoader and
          spec.loader is loader and spec.origin is None and not spec.has_location and
          type(spec.name) is str and spec.name == name and
          type(values.get("__name__")) is str and values["__name__"] == name and
          type(spec.submodule_search_locations) is _NamespacePath and
          values.get("__path__") is spec.submodule_search_locations,
          "LOCAL_LOADER_GENUINE_NAMESPACE_SPEC_REQUIRED")
    locations = tuple(spec.submodule_search_locations)
    _need(len(locations) == 1 and type(locations[0]) is str and
          _path(locations[0]) == _path(expected),
          "LOCAL_LOADER_NAMESPACE_ORIGINAL_DIRECTORY_REQUIRED")
    _need(function(original_custody, name) is module,
          "LOCAL_LOADER_ORIGINAL_CATALOG_NAMESPACE_RETURN")
    _catalog_guard_same(catalog_binding)
    return module

def _guard(original_custody, selected, name, module, catalog_binding):
    _need(type(name) is str and name in selected and type(module) is ModuleType,
          "LOCAL_LOADER_FIXED_GENUINE_MODULE_REQUIRED")
    guard = _catalog_guard_same(catalog_binding)
    row, physical, raw = selected[name]
    actual = vars(module)
    origin = physical["physical_pin"]["path"]
    _need(type(actual.get("__name__")) is str and actual["__name__"] == name and
          sys.modules.get(name) is module and
          _path(actual.get("__file__")) == _path(origin) and
          original_custody.member_raw(row["member_id"]) is raw,
          "LOCAL_LOADER_ORIGINAL_MODULE_RAW_IDENTITY")
    parent_name, _, child_name = name.rpartition(".")
    if parent_name:
        parent = sys.modules.get(parent_name)
        if parent_name in {row[0] for row in _FIXED_NAMESPACE_ANCHORS}:
            _namespace_guard(original_custody, selected, parent_name, parent, catalog_binding)
        else:
            _need(parent_name in selected and type(parent) is ModuleType,
                  "LOCAL_LOADER_CANONICAL_SOURCE_PARENT_REQUIRED")
        _need(vars(parent).get(child_name) is module,
              "LOCAL_LOADER_CANONICAL_PARENT_CHILD_IDENTITY_REQUIRED")
    return guard(custody=original_custody, member_id=row["member_id"], module=module)

def _plan():
    names = tuple(row[0] for row in _SOURCE_ROWS) + (OWN_MODULE,) + tuple(
        row[0] for row in _FIXED_NAMESPACE_ANCHORS)
    _need(len(set(names)) == len(names), "LOCAL_LOADER_FIXED_MODULE_NAMES_UNIQUE")
    # Only this actual initializer/child pair is one standard import unit.
    # No incomplete module is admitted by a Source baseline.
    def unit(name):
        return (_SOURCE_C_INITIALIZATION_FAMILY[0]
                if name in _SOURCE_C_INITIALIZATION_FAMILY else name)
    units = tuple(dict.fromkeys(unit(name) for name in names))
    dependencies = {name: set() for name in units}
    for name in names:
        parent = name.rpartition(".")[0]
        if parent:
            _need(parent in names, "LOCAL_LOADER_GENUINE_PARENT_NOT_DELIVERED")
            if unit(parent) != unit(name):
                dependencies[unit(name)].add(unit(parent))
    for source, target, conditional, line in _IMPORT_EDGES:
        _need(source in names and target in names and
              type(conditional) is bool and type(line) is int and line > 0,
              "LOCAL_LOADER_FIXED_IMPORT_EDGE_REQUIRED")
        if not conditional and unit(source) != unit(target):
            dependencies[unit(source)].add(unit(target))
    dependencies[OWN_MODULE].add("mas_installed_product.installed_package_closure")
    order, remaining = [], list(units)
    while remaining:
        ready = tuple(name for name in remaining
                      if dependencies[name].issubset(order))
        _need(bool(ready), "LOCAL_LOADER_EAGER_IMPORT_CYCLE_REFUSED")
        for name in ready:
            order.append(name)
            remaining.remove(name)
    expanded = []
    for name in order:
        expanded.extend(_SOURCE_C_INITIALIZATION_FAMILY
                        if name == _SOURCE_C_INITIALIZATION_FAMILY[0] else (name,))
    return tuple(expanded)

def inspect_fixed_source_selection_v1(*, original_custody):
    """Pure held selection inspection; not module execution or qualification."""
    catalog_binding = _catalog_guard_binding()
    _catalog_guard_same(catalog_binding)
    selected = _members(original_custody)
    result = []
    for name in _plan():
        if name in {row[0] for row in _FIXED_NAMESPACE_ANCHORS}:
            result.append(MappingProxyType({"logical_module": name,
                "member_id": None, "relative_path": None,
                "physical_origin": _namespace_origin(selected, name),
                "raw_bytes": None, "raw_sha256": None, "is_package": True,
                "kind": "FIXED_GENUINE_NAMESPACE_NOT_SOURCE_MEMBER"}))
            continue
        row, physical, raw = selected[name]
        result.append(MappingProxyType({
            "logical_module": name,
            "member_id": row["member_id"],
            "relative_path": row["relative_path"],
            "physical_origin": physical["physical_pin"]["path"],
            "raw_bytes": len(raw),
            "raw_sha256": hashlib.sha256(raw).hexdigest(),
            "is_package": row["relative_path"].endswith("/__init__.py"),
        }))
    _catalog_guard_same(catalog_binding)
    return tuple(result)

def _runtime_files(original_custody):
    rows = {}
    for member in original_custody.parsed.data["members"]:
        if member["classification"] != "installed_runtime_data":
            continue
        physical = original_custody.member_selection(member["member_id"])
        path = _path(physical["physical_pin"]["path"])
        _need(path not in rows, "LOCAL_LOADER_DUPLICATE_RUNTIME_ORIGIN")
        raw = original_custody.member_raw(member["member_id"])
        _need(_pin(raw) == (member["bytes"], member["sha256"]),
              "LOCAL_LOADER_RUNTIME_HELD_RAW_JOIN")
        rows[path] = (member["member_id"], raw, member["bytes"], member["sha256"])
    # The genuine LocalClosureCustody class owns this finite interface. It
    # borrows retained raw from the same original physical owner, never a path
    # reader, callback, reimport, or get_code fallback.
    for physical in LocalClosureCustody.original_runtime_selections_v1(original_custody):
        if physical["classification"] != "installed_runtime_data":
            continue
        pin = physical["physical_pin"]
        path = _path(pin["path"])
        _need(path not in rows, "LOCAL_LOADER_DUPLICATE_ORIGINAL_RUNTIME_ORIGIN")
        raw = LocalClosureCustody.original_runtime_raw_v1(
            original_custody, physical["member_id"])
        _need(type(raw) is bytes and _pin(raw) == (pin["bytes"], pin["sha256"]),
              "LOCAL_LOADER_ORIGINAL_RUNTIME_HELD_RAW_JOIN")
        rows[path] = (physical["member_id"], raw, pin["bytes"], pin["sha256"])
    return rows

def _runtime_observations(original_custody, *, _original_peer_record=None):
    excluded = {} if _original_peer_record is None else _finite_source_peer_runtime_partition(_original_peer_record)
    files = _runtime_files(original_custody)
    observations = []
    for key, module in tuple(sys.modules.items()):
        _need(type(key) is str, "LOCAL_LOADER_RUNTIME_MODULE_KEY_REQUIRED")
        if key in excluded:
            _need(module is excluded[key], "LOCAL_SOURCE_PEER_EXACT_RUNTIME_PARTITION_REQUIRED")
            continue
        if key == "__main__" or key in {row[0] for row in _SOURCE_ROWS} | {OWN_MODULE} | {
                row[0] for row in _FIXED_NAMESPACE_ANCHORS}:
            continue
        _need(type(key) is str and type(module) is ModuleType,
              "LOCAL_LOADER_RUNTIME_ORIGINAL_MODULE_REQUIRED")
        values = vars(module)
        spec = values.get("__spec__")
        _missing(type(spec) is importlib.machinery.ModuleSpec,
                 "LOCAL_LOADER_RUNTIME_REAL_MODULESPEC_NOT_DELIVERED")
        namespace_name = values.get("__name__")
        fixed_frozen_names = {"_frozen_importlib": "importlib._bootstrap",
                              "_frozen_importlib_external": "importlib._bootstrap_external",
                              "_collections_abc": "collections.abc"}
        _need(sys.modules.get(spec.name) is module and
              sys.modules.get(namespace_name) is module and
              (spec.name == namespace_name or
               spec.origin == "frozen" and
               spec.loader is importlib.machinery.FrozenImporter and
               fixed_frozen_names.get(spec.name) == namespace_name),
              "LOCAL_LOADER_RUNTIME_MODULESPEC_NAME_JOIN")
        filename = values.get("__file__")
        if spec.origin == "built-in":
            _need(spec.loader is importlib.machinery.BuiltinImporter,
                  "LOCAL_LOADER_GENUINE_BUILTIN_LOADER_REQUIRED")
            kind, file_row = "built-in", None
            _need(filename is None, "LOCAL_LOADER_BUILTIN_HAS_UNEXPECTED_FILE")
        elif spec.origin == "frozen":
            _need(spec.loader is importlib.machinery.FrozenImporter,
                  "LOCAL_LOADER_GENUINE_FROZEN_LOADER_REQUIRED")
            kind, file_row = "frozen", None
            if filename is not None:
                _missing(_path(filename) in files,
                         "LOCAL_LOADER_FROZEN_RUNTIME_RAW_HOLD_NOT_DELIVERED")
                file_row = files[_path(filename)]
        else:
            _missing(type(filename) is str and _path(filename) in files,
                     "LOCAL_LOADER_RUNTIME_ORIGIN_RAW_HOLD_NOT_DELIVERED")
            _need(type(spec.loader) in (importlib.machinery.SourceFileLoader,
                                       importlib.machinery.ExtensionFileLoader,
                                       importlib.machinery.SourcelessFileLoader) and
                  _path(spec.origin) == _path(filename) and spec.has_location,
                  "LOCAL_LOADER_GENUINE_RUNTIME_FILE_ORIGIN_REQUIRED")
            kind, file_row = "held-file", files[_path(filename)]
        observations.append((key, module, spec, spec.name, spec.origin,
                             spec.loader, filename, kind, file_row))
    original_custody.replay()
    return tuple(observations)

def _external_runtime_requirements(observations):
    # _runtime_observations has already verified actual ModuleSpecs, module
    # identity and same-custody exact raw/runtime physical origins.
    by_name = {row[0]: row for row in observations}
    for source, name, exports in _EXTERNAL_IMPORT_REQUIREMENTS:
        _need(source in {row[0] for row in _SOURCE_ROWS},
              "LOCAL_LOADER_EXTERNAL_IMPORT_SOURCE_JOIN")
        _missing(name in by_name,
                 "LOCAL_LOADER_EXACT_EXTERNAL_RUNTIME_PRELOAD_NOT_DELIVERED:" + name)
        module = by_name[name][1]
        namespace = vars(module)
        _missing(by_name[name][7] == "held-file" and
                 all(export in namespace for export in exports),
                 "LOCAL_LOADER_EXACT_EXTERNAL_RUNTIME_EXPORT_NOT_DELIVERED:" + name)
    return tuple((source, name, exports) for source, name, exports in
                 _EXTERNAL_IMPORT_REQUIREMENTS)

class _FiniteImportBoundary:
    """Temporary fixed import boundary; no caller-supplied importer callback."""
    def __init__(self):
        self.active = False
        self.installed = False
        self.audit_registered = False
        self.original_peer_record = None
        self.source_names = frozenset(row[0] for row in _SOURCE_ROWS) | {OWN_MODULE} | {
            row[0] for row in _FIXED_NAMESPACE_ANCHORS}
    def find_spec(self, fullname, path=None, target=None):
        if not self.active:
            return None
        if fullname in self.source_names or fullname == "mas_installed_product" or \
                fullname.startswith("mas_installed_product.") or \
                fullname == "mas_source_c_static_consumer" or \
                fullname.startswith("mas_source_c_static_consumer.") or \
                fullname == "docs" or fullname.startswith("docs."):
            # The genuine parent/target must have been loaded in the eager plan.
            # Returning its normal FileSpec here would read the path a second
            # time through get_code; never do that on behalf of an unmet import.
            raise LocalSourceLoadRefusal("LOCAL_LOADER_UNMET_FIXED_SOURCE_IMPORT")
        spec = importlib.machinery.BuiltinImporter.find_spec(fullname, path, target)
        if spec is not None:
            return spec
        spec = importlib.machinery.FrozenImporter.find_spec(fullname, path, target)
        if spec is not None:
            return spec
        raise LocalSourceLoadUnavailable("LOCAL_LOADER_RUNTIME_PRELOAD_NOT_DELIVERED")
    def audit(self, event, args):
        if self.active and (event in _FORBIDDEN_AUDIT_EVENTS or event.startswith("winreg.")):
            raise LocalSourceLoadRefusal("LOCAL_LOADER_SOURCE_ENGINEERING_EFFECT_REFUSED:" + event)
    def attach(self):
        _need(not self.installed and not self.active,
              "LOCAL_LOADER_IMPORT_BOUNDARY_ALREADY_INSTALLED")
        if not self.audit_registered:
            sys.addaudithook(self.audit)
            self.audit_registered = True
        sys.meta_path.insert(0, self)
        self.installed = True
        self.active = True
        record = self.original_peer_record
        if record is not None:
            observe = _finite_source_peer_kernel_function(record["peer_binding"], "_finite_session_observe_boundary_v1")
            observe(record["source_session"], original_boundary=self)
    def detach(self):
        self.active = False
        if self.installed:
            positions = tuple(i for i, value in enumerate(sys.meta_path) if value is self)
            _need(len(positions) == 1, "LOCAL_LOADER_IMPORT_BOUNDARY_IDENTITY_DRIFT")
            sys.meta_path.pop(positions[0])
            self.installed = False
            record = self.original_peer_record
            if record is not None and record["first"] is None and record["phase"] == "SOURCE_LOAD_ACTIVE":
                observe = _finite_source_peer_kernel_function(record["peer_binding"], "_finite_session_observe_boundary_v1")
                observe(record["source_session"], original_boundary=self)

def _failure_data(original_error, loader):
    return {
        "first": original_error,
        "secondary": tuple(loader._secondary),
        "status": "SOURCE_LOAD_FAILED",
        "loaded_modules": tuple(loader._loaded_order),
        "partial_module": loader._partial_name,
        "partial_module_retained": loader._partial_module is not None,
        "same_physical_owner_closed_by_loader": False,
        "no_grants": dict(NO_GRANTS),
    }

def _remember(original_error, loader):
    _FAILURES[id(original_error)] = (original_error, _failure_data(original_error, loader))

def loader_failure_custody(original_error):
    row = _FAILURES.get(id(original_error))
    if row is None or row[0] is not original_error:
        return None
    data = row[1]
    return {
        "first": data["first"],
        "secondary": tuple(data["secondary"]),
        "status": data["status"],
        "loaded_modules": tuple(data["loaded_modules"]),
        "partial_module": data["partial_module"],
        "partial_module_retained": data["partial_module_retained"],
        "same_physical_owner_closed_by_loader": False,
        "no_grants": dict(data["no_grants"]),
    }

class _FiniteSourcePeerObjectSeals:
    """Original immutable local references; no qualification credential."""
    __slots__ = ("registry", "capsule_class", "phases", "function_seals")

    def __init__(self, registry, capsule_class, phases, function_seals):
        object.__setattr__(self, "registry", registry)
        object.__setattr__(self, "capsule_class", capsule_class)
        object.__setattr__(self, "phases", phases)
        object.__setattr__(self, "function_seals", function_seals)

    def __setattr__(self, name, value):
        raise LocalSourceLoadRefusal("LOCAL_SOURCE_PEER_ORIGINAL_SEAL_CONTAINER_IMMUTABLE")


def _finite_source_peer_seal_state(value):
    """Keep original globals identity as an integer, avoiding cyclic DATA seals."""
    if type(value) is FunctionType:
        return ("function", value, value.__code__, id(value.__globals__),
                _catalog_value_state(value.__defaults__, sys.modules[OWN_MODULE]),
                _catalog_value_state(value.__kwdefaults__, sys.modules[OWN_MODULE]),
                value.__closure__)
    if type(value) is type:
        return ("class", value, tuple((name, _finite_source_peer_seal_state(item))
                                      for name, item in vars(value).items()))
    if type(value) in (staticmethod, classmethod):
        return ("method", value, _finite_source_peer_seal_state(value.__func__))
    if type(value) is property:
        return ("property", value, _finite_source_peer_seal_state(value.fget),
                _finite_source_peer_seal_state(value.fset), _finite_source_peer_seal_state(value.fdel))
    return ("reference", value)


def _finite_source_peer_seal_same(state, value):
    if state[0] == "function":
        return (value is state[1] and type(value) is FunctionType and value.__code__ is state[2] and
                id(value.__globals__) == state[3] and value.__globals__ is globals() and
                _catalog_value_same(state[4], value.__defaults__) and
                _catalog_value_same(state[5], value.__kwdefaults__) and value.__closure__ is state[6])
    if state[0] == "class":
        return (value is state[1] and type(value) is type and
                tuple(vars(value)) == tuple(name for name, _ in state[2]) and
                all(_finite_source_peer_seal_same(old, vars(value)[name]) for name, old in state[2]))
    if state[0] == "method":
        return (value is state[1] and _finite_source_peer_seal_same(state[2], value.__func__))
    if state[0] == "property":
        return (value is state[1] and _finite_source_peer_seal_same(state[2], value.fget) and
                _finite_source_peer_seal_same(state[3], value.fset) and
                _finite_source_peer_seal_same(state[4], value.fdel))
    return value is state[1]


# Inserted into the fixed Source45 module, before InstalledSourceLoader.
_FINITE_SOURCE_PEER_CAPSULES = {}
_FINITE_SOURCE_PEER_PHASES = (
    "SOURCE_HELD_UNBOUND", "PEER_BOUND", "SOURCE_LOAD_ACTIVE",
    "SOURCE_SEALED_NOT_QUALIFIED", "FAILED_RETAINED", "CLOSED",
)
_ROOT_FINITE_SOURCE_PEER_ALIASES = (
    "fixed_verified_byte_loader", "root_offline_control_state.fixed_verified_byte_loader",
)
# Selected by the exact owning Source successor, never a runtime credential.
_ROOT_FINITE_SOURCE_PEER_ACCEPTING_JOIN_STATE = "ORIGINAL_P_SEED_K_SESSION_SOURCE_ONLY"


class _OriginalFiniteSourcePeerCapsule:
    __slots__ = ()

    def __init__(self, marker):
        frame = sys._getframe(1)
        _need(marker is _FINITE_SOURCE_PEER_CAPSULES and frame.f_globals is globals() and
              frame.f_code is _finite_source_peer_register.__code__,
              "LOCAL_SOURCE_PEER_PRIVATE_FACTORY_REQUIRED")


def _finite_source_peer_phase_next(current, event):
    """Pure validation. No state here is native/runtime qualification."""
    _need(type(current) is str and current in _FINITE_SOURCE_PEER_PHASES and type(event) is str,
          "LOCAL_SOURCE_PEER_PHASE_REQUIRED")
    if event == "FAIL" and current != "CLOSED":
        return "FAILED_RETAINED"
    if event == "OWNER_CLOSED" and current != "CLOSED":
        return "CLOSED"
    transitions = {
        ("SOURCE_HELD_UNBOUND", "GENUINE_PEER_BOUND"): "PEER_BOUND",
        ("PEER_BOUND", "BEGIN_FINITE_SOURCE_LOAD"): "SOURCE_LOAD_ACTIVE",
        ("SOURCE_LOAD_ACTIVE", "SEAL_EXACT_SOURCE_SET"): "SOURCE_SEALED_NOT_QUALIFIED",
    }
    _need((current, event) in transitions, "LOCAL_SOURCE_PEER_PHASE_TRANSITION_REFUSED")
    return transitions[current, event]


def _finite_source_peer_check_originals():
    seals = _FINITE_SOURCE_PEER_OBJECT_SEALS
    for name in ("_need", "_catalog_value_same", "_finite_source_peer_seal_same"):
        state, actual = seals.function_seals[name], globals().get(name)
        if not (actual is state[1] and type(actual) is FunctionType and
                actual.__code__ is state[2] and id(actual.__globals__) == state[3] and actual.__globals__ is globals()):
            raise LocalSourceLoadRefusal("LOCAL_SOURCE_PEER_DECLARED_GUARD_CALLEE_BINDING_CODE_DRIFT")
    _need(_FINITE_SOURCE_PEER_CAPSULES is seals.registry and
          _OriginalFiniteSourcePeerCapsule is seals.capsule_class and
          _FINITE_SOURCE_PEER_PHASES is seals.phases and
          _FINITE_SOURCE_PEER_FUNCTION_SEALS is seals.function_seals,
          "LOCAL_SOURCE_PEER_PRIVATE_OBJECT_SEAL_DRIFT")
    for name, state in _FINITE_SOURCE_PEER_FUNCTION_SEALS.items():
        _need(_finite_source_peer_seal_same(state, globals().get(name)),
              "LOCAL_SOURCE_PEER_ORIGINAL_FUNCTION_CLASS_CODE_GLOBALS_DRIFT")
    module = sys.modules.get(OWN_MODULE)
    _need(type(module) is ModuleType and vars(module) is globals(),
          "LOCAL_SOURCE_PEER_ORIGINAL_OWNING_MODULE_REQUIRED")


def _finite_source_peer_record(original_capsule):
    # Find the original private record before any fallible seal check. A second
    # drift cannot replace the retained first cause, even after a seal changes.
    registry = _FINITE_SOURCE_PEER_OBJECT_SEALS.registry
    record = registry.get(id(original_capsule))
    genuine_record = type(record) is dict and record.get("original") is original_capsule
    if genuine_record and record["first"] is not None:
        raise record["first"]
    try:
        if not (type(original_capsule) is _FINITE_SOURCE_PEER_OBJECT_SEALS.capsule_class and genuine_record):
            raise LocalSourceLoadRefusal("LOCAL_SOURCE_PEER_GENUINE_PRIVATE_CAPSULE_REQUIRED")
        check_state = _FINITE_SOURCE_PEER_OBJECT_SEALS.function_seals["_finite_source_peer_check_originals"]
        check = globals().get("_finite_source_peer_check_originals")
        if not (check is check_state[1] and type(check) is FunctionType and
                check.__code__ is check_state[2] and id(check.__globals__) == check_state[3] and check.__globals__ is globals()):
            raise LocalSourceLoadRefusal("LOCAL_SOURCE_PEER_DECLARED_SEAL_CALLEE_BINDING_CODE_DRIFT")
        check()
        _need(record["phase"] in _FINITE_SOURCE_PEER_PHASES,
              "LOCAL_SOURCE_PEER_PRIVATE_PHASE_DRIFT")
        return record
    except BaseException as error:
        if genuine_record:
            if record["first"] is None:
                record["first"] = error
            elif error is not record["first"]:
                record["secondary"].append(error)
            if record["phase"] != "CLOSED":
                record["phase"] = "FAILED_RETAINED"
            raise record["first"]
        raise


def _finite_source_peer_register(original_custody, snapshot):
    frame = sys._getframe(1)
    _need(frame.f_globals is globals() and
          frame.f_code is prepare_original_finite_source_peer_capsule_v1.__code__,
          "LOCAL_SOURCE_PEER_ORIGINAL_FACTORY_FRAME_REQUIRED")
    capsule = _OriginalFiniteSourcePeerCapsule(_FINITE_SOURCE_PEER_CAPSULES)
    _FINITE_SOURCE_PEER_CAPSULES[id(capsule)] = dict(
        original=capsule, owner=original_custody, snapshot=snapshot,
        phase="SOURCE_HELD_UNBOUND", first=None, secondary=[], replay_active=False,
        peer_binding=snapshot["seed_binding"], source_session=None, boundary=snapshot["original_boundary"], original_loader=None)
    return capsule


def _finite_source_peer_source_row(custody, selected, name, module, binding):
    exports = _guard(custody, selected, name, module, binding)
    member, physical, raw = selected[name]
    namespace = vars(module)
    spec, loader = namespace.get("__spec__"), namespace.get("__loader__")
    _need(type(spec) is importlib.machinery.ModuleSpec and loader is spec.loader,
          "LOCAL_SOURCE_PEER_ORIGINAL_MAS_SPEC_LOADER_REQUIRED")
    return dict(kind="mas_installed_source", names=(name,), module=module,
        namespace=namespace, spec=spec, loader=loader,
        spec_state=_catalog_value_state(vars(spec), module),
        origin=physical["physical_pin"]["path"], member=member, physical=physical,
        raw=raw, exports=exports,
        # A preloaded module has no original top-level Code object available.
        # Guard comparison compilation never becomes such an original object.
        original_top_code=None)


def _finite_source_peer_public_rows(rows, original_owner):
    return tuple(MappingProxyType(dict(
        kind=row["kind"], names=row["names"], original_module=row["module"],
        original_namespace=row["namespace"], original_spec=row["spec"],
        original_loader=row["loader"], physical_origin=row["origin"],
        member=row["member"], source=MappingProxyType(dict(logical_module=row["names"][0])),
        original_raw=row["raw"], original_top_code=row["original_top_code"],
        actual_export_objects=tuple((name, "function" if type(value) is FunctionType
            else "class" if type(value) is type else "object", value)
            for name, value in row["exports"]),
        original_physical_owner=original_owner)) for row in rows)


def prepare_original_finite_source_peer_capsule_v1(*, original_custody, original_source_seed=None):
    """Pre-Role original bootstrap4 Source face; no runtime observation/grant."""
    if type(original_custody) is not LocalClosureCustody:
        raise LocalSourceLoadRefusal("LOCAL_SOURCE_PEER_ORIGINAL_LOCAL_CUSTODY_REQUIRED")
    key = ("original_owner_attempt", id(original_custody))
    prior = _FINITE_SOURCE_PEER_OBJECT_SEALS.registry.get(key)
    if prior is not None:
        _need(prior["owner"] is original_custody, "LOCAL_SOURCE_PEER_OWNER_IDENTITY_DRIFT")
        if prior["capsule"] is not None:
            _finite_source_peer_record(prior["capsule"])
        if prior["first"] is not None:
            raise prior["first"]
        _need(prior["capsule"] is not None, "LOCAL_SOURCE_PEER_FACTORY_REENTRY_REFUSED")
        raise LocalSourceLoadRefusal("LOCAL_SOURCE_PEER_FACTORY_ALREADY_CONSUMED")
    _finite_source_peer_check_originals()
    attempt = dict(owner=original_custody, capsule=None, first=None)
    _FINITE_SOURCE_PEER_CAPSULES[key] = attempt
    try:
        seed_binding = (None if original_source_seed is None else
            _finite_source_peer_seed_binding(original_custody, original_source_seed, sys._getframe(1)))
        binding = _catalog_guard_binding()
        selected = _members(original_custody)
        rows = tuple(_finite_source_peer_source_row(original_custody, selected, name,
            sys.modules.get(name), binding) for name in BOOTSTRAP_MODULES)
        if seed_binding is not None:
            boot = seed_binding["seed_face"][4]
            _need(type(boot) is tuple and len(boot) == len(rows), "LOCAL_SOURCE_PEER_ORIGINAL_BOOTSTRAP_CODE_COUNT")
            for row, captured in zip(rows, boot):
                _need(captured["original_module"] is row["module"] and
                      captured["original_namespace"] is row["namespace"] and
                      captured["original_spec"] is row["spec"] and captured["original_loader"] is row["loader"] and
                      captured["original_raw"] == row["raw"] and type(captured["original_top_code"]) is CodeType and
                      _catalog._code_state(captured["original_top_code"]) == _catalog._code_state(
                          compile(row["raw"], row["origin"], "exec", dont_inherit=True)),
                      "LOCAL_SOURCE_PEER_ORIGINAL_BOOTSTRAP_EXEC_CODE_JOIN")
                native = _finite_source_peer_native_selection(original_custody, row["names"][0], selected)
                _need(native["physical_identity"] == captured["original_physical_identity"] and
                      native["ancestors"] == captured["original_ancestor_identities"],
                      "LOCAL_SOURCE_PEER_BOOTSTRAP_CROSS_OWNER_NATIVE_JOIN")
                row["original_top_code"] = captured["original_top_code"]
        snapshot = dict(owning_module=sys.modules[OWN_MODULE], custody=original_custody,
            original_source_seed=original_source_seed, seed_binding=seed_binding,
            physical_owner=original_custody.physical, parsed=original_custody.parsed,
            manifest_raw=original_custody.parsed.raw, selected=selected,
            catalog_binding=binding, rows=rows, eligible_source_names=_plan(),
            public_rows=_finite_source_peer_public_rows(rows, original_custody.physical),
            original_boundary=_FiniteImportBoundary(),
            original_meta_path=tuple(sys.meta_path), original_sys_path=tuple(sys.path))
        _finite_source_peer_replay_local(original_custody, snapshot)
        capsule = _finite_source_peer_register(original_custody, snapshot)
        attempt["capsule"] = capsule
        return capsule
    except BaseException as error:
        attempt["first"] = error
        raise


def _finite_source_peer_replay_local(custody, snapshot):
    """Same own physical/raw/Source Code/exports only; never call Root/full replay."""
    _need(type(custody) is LocalClosureCustody and custody is snapshot["custody"] and
          custody.physical is snapshot["physical_owner"] and
          custody.parsed is snapshot["parsed"] and custody.parsed.raw is snapshot["manifest_raw"],
          "LOCAL_SOURCE_PEER_LOCAL_PHYSICAL_PARSED_IDENTITY_DRIFT")
    _catalog_guard_same(snapshot["catalog_binding"])
    current = _members(custody)
    before = snapshot["selected"]
    _need(tuple(current) == tuple(before) and all(all(a is b for a, b in zip(
              current[name], before[name])) for name in current),
          "LOCAL_SOURCE_PEER_ORIGINAL_MEMBER_RAW_SNAPSHOT_DRIFT")
    for row in snapshot["rows"]:
        module = row["module"]
        _need(type(module) is ModuleType and vars(module) is row["namespace"] and
              all(sys.modules.get(name) is module for name in row["names"]) and
              module.__spec__ is row["spec"] and module.__loader__ is row["loader"] and
              _path(module.__file__) == _path(row["origin"]) and
              _catalog_value_same(row["spec_state"], vars(module.__spec__)) and
              custody.member_raw(row["member"]["member_id"]) is row["raw"],
              "LOCAL_SOURCE_PEER_ORIGINAL_MODULE_SPEC_LOADER_RAW_DRIFT")
        exports = _guard(custody, before, row["names"][0], module, snapshot["catalog_binding"])
        _need(len(exports) == len(row["exports"]) and all(name == old_name and value is old
              for (name, value), (old_name, old) in zip(exports, row["exports"])),
              "LOCAL_SOURCE_PEER_ORIGINAL_CODE_EXPORT_DRIFT")
    LocalClosureCustody.replay(custody)


def replay_original_finite_source_peer_local_v1(original_capsule):
    record = _finite_source_peer_record(original_capsule)
    try:
        _need(record["phase"] != "CLOSED", "LOCAL_SOURCE_PEER_OWNER_CLOSED")
        _need(not record["replay_active"], "LOCAL_SOURCE_PEER_LOCAL_REENTRY_REFUSED")
        phase, snapshot = record["phase"], record["snapshot"]
        record["replay_active"] = True
        _finite_source_peer_replay_local(record["owner"], snapshot)
        _need(record["phase"] == phase and record["snapshot"] is snapshot and record["first"] is None,
              "LOCAL_SOURCE_PEER_SAME_PHASE_PRIVATE_SNAPSHOT_DRIFT")
    except BaseException as error:
        if record["first"] is None:
            record["first"] = error
        elif error is not record["first"]:
            record["secondary"].append(error)
        if record["phase"] != "CLOSED":
            record["phase"] = "FAILED_RETAINED"
        raise record["first"]
    finally:
        record["replay_active"] = False
    return None


def original_finite_source_peer_rows_v1(original_capsule):
    replay_original_finite_source_peer_local_v1(original_capsule)
    return _finite_source_peer_record(original_capsule)["snapshot"]["public_rows"]


def original_finite_source_peer_status_v1(original_capsule):
    record = _finite_source_peer_record(original_capsule)
    return MappingProxyType(dict(schema_version="mas-original-finite-source-peer-capsule/1.0-source-proposed",
        phase=record["phase"], original_owner=record["owner"],
        original_physical_owner=record["snapshot"]["physical_owner"],
        owning_module=record["snapshot"]["owning_module"], owning_class=InstalledSourceLoader,
        factory=prepare_original_finite_source_peer_capsule_v1,
        local_replay=replay_original_finite_source_peer_local_v1,
        eligible_source_names=record["snapshot"]["eligible_source_names"],
        original_meta_path=record["snapshot"]["original_meta_path"],
        original_sys_path=record["snapshot"]["original_sys_path"],
        original_boundary=record["boundary"], original_loader=record["original_loader"],
        first=record["first"], local_replay_active=record["replay_active"],
        original_peer_credential=None if record["source_session"] is None else record["peer_binding"]["capsule"],
        original_source_session=record["source_session"], independent_native_acceptance=None,
        peer_join_status="ORIGINAL_SOURCE_SESSION_BOUND_NOT_QUALIFIED" if record["source_session"] is not None
                         else "ORIGINAL_SOURCE_SESSION_NOT_BOUND",
        resource_disposition="ORIGINAL_MAS_PHYSICAL_OWNER_RETAINS_AND_CLOSES_ALL_HANDLES",
        runtime_qualification_created=False, native_qualification_created=False,
        Role_action_created=False, scientific_ready=False))


def _finite_source_peer_code_tree(code):
    yield code
    for value in code.co_consts:
        if type(value) is CodeType:
            yield from _finite_source_peer_code_tree(value)


def _finite_source_peer_root_binding(original_root_capsule):
    """Exact Root Source/private origin association, never arbitrary callbacks."""
    kernel = sys.modules.get(_ROOT_FINITE_SOURCE_PEER_ALIASES[0])
    _need(type(kernel) is ModuleType and all(sys.modules.get(name) is kernel
          for name in _ROOT_FINITE_SOURCE_PEER_ALIASES), "LOCAL_SOURCE_PEER_EXACT_ROOT_KERNEL_ALIASES")
    namespace = vars(kernel)
    capsule_class, registry = namespace.get("_OriginalFiniteSourcePeerCapsule"), namespace.get("_FINITE_SOURCE_PEER_CAPSULES")
    _need(type(capsule_class) is type and type(original_root_capsule) is capsule_class and
          type(registry) is dict, "LOCAL_SOURCE_PEER_ROOT_GENUINE_PRIVATE_CLASS_REGISTRY_REQUIRED")
    record = registry.get(id(original_root_capsule))
    _need(type(record) is dict and record.get("original") is original_root_capsule and
          type(record.get("snapshot")) is dict, "LOCAL_SOURCE_PEER_ROOT_GENUINE_PRIVATE_RECORD_REQUIRED")
    snapshot, owner = record["snapshot"], record["owner"]
    _need(type(owner) is namespace.get("FixedVerifiedByteLoader") and
          snapshot["owning_module"] is kernel, "LOCAL_SOURCE_PEER_ROOT_ORIGINAL_OWNER_MODULE_REQUIRED")
    kernel_rows = tuple(row for row in snapshot["rows"] if row["kind"] == "root_original_kernel")
    _need(len(kernel_rows) == 1, "LOCAL_SOURCE_PEER_ROOT_ONE_ORIGINAL_KERNEL_REQUIRED")
    raw = kernel_rows[0]["raw"]
    member = kernel_rows[0]["member"]
    _need(type(member) is dict and _pin(raw) == (member["bytes"], member["sha256"]) and
          owner._raw[member["id"]] is raw and
          kernel_rows[0]["module"] is kernel and kernel_rows[0]["namespace"] is namespace and
          kernel.__file__ == kernel_rows[0]["origin"], "LOCAL_SOURCE_PEER_ROOT_EXACT_SOURCE_RAW_ORIGIN_JOIN")
    # root-kernel-publisher-annotations-comparison/1.0: independently selected
    # publisher Source inherits annotations; never choose flags from peer Code.
    # Literal policy belongs to this sealed function Code, not a new mutable flag.
    expected = compile(raw, kernel.__file__, "exec", flags=0x1000000,
                       dont_inherit=True, optimize=0)
    expected_codes = {_catalog._code_state(code) for code in _finite_source_peer_code_tree(expected)}
    functions = {}
    for name in ("replay_original_finite_source_peer_local_v1", "original_finite_source_peer_rows_v1",
                 "original_finite_source_peer_status_v1", "require_original_finite_source_peer_join_v1",
                 "_finite_peer_exports", "_finite_peer_exports_same", "_finite_peer_export_objects",
                 "_finite_session_record", "_finite_session_accepting_record", "_native_cache_session_v1",
                 "advance_original_finite_source_session_v1", "original_finite_source_session_snapshot_v1",
                 "replay_original_joint_source_checkpoint_v1", "_finite_session_observe_boundary_v1",
                 "_finite_session_observe_publication_v1"):
        fn = namespace.get(name)
        _need(type(fn) is FunctionType and fn.__globals__ is namespace and
              fn.__code__.co_name == name and fn.__code__.co_filename == kernel.__file__ and
              _catalog._code_state(fn.__code__) in expected_codes and fn.__closure__ is None,
              "LOCAL_SOURCE_PEER_ROOT_EXACT_ORIGINAL_FUNCTION_CODE_GLOBALS_REQUIRED")
        functions[name] = (fn, fn.__code__, fn.__globals__)
    binding = dict(capsule=original_root_capsule, kernel=kernel, namespace=namespace,
        registry=registry, record=record, snapshot=snapshot, owner=owner, raw=raw, functions=functions)
    _finite_source_peer_root_binding_same(binding)
    # Actual self-held Source facts are not independent acceptance. No Root
    # function is invoked until its independent original accepting join exists.
    return binding


def _finite_source_peer_root_binding_same(binding):
    _need(all(sys.modules.get(name) is binding["kernel"] for name in _ROOT_FINITE_SOURCE_PEER_ALIASES) and
          vars(binding["kernel"]) is binding["namespace"] and
          binding["namespace"].get("_FINITE_SOURCE_PEER_CAPSULES") is binding["registry"] and
          binding["registry"].get(id(binding["capsule"])) is binding["record"] and
          binding["record"]["snapshot"] is binding["snapshot"] and
          binding["record"]["owner"] is binding["owner"] and binding["record"]["first"] is None,
          "LOCAL_SOURCE_PEER_ROOT_PRIVATE_SNAPSHOT_IDENTITY_DRIFT")
    for name, (fn, code, namespace) in binding["functions"].items():
        _need(binding["namespace"].get(name) is fn and fn.__code__ is code and
              fn.__globals__ is namespace is binding["namespace"],
              "LOCAL_SOURCE_PEER_ROOT_ORIGINAL_FUNCTION_BINDING_DRIFT")


def _finite_source_peer_import_surface(record, boundary, active):
    """Finite original finder order; no unknown finder or sys.path change."""
    _need(type(active) is bool and boundary is record["boundary"] and
          type(boundary) is _FiniteImportBoundary and record["phase"] ==
          ("SOURCE_LOAD_ACTIVE" if active else "PEER_BOUND"),
          "LOCAL_SOURCE_PEER_ORIGINAL_BOUNDARY_PHASE_REQUIRED")
    snapshot = record["snapshot"]
    expected = ((boundary,) + snapshot["original_meta_path"] if active
                else snapshot["original_meta_path"])
    _need(len(sys.meta_path) == len(expected) and all(a is b for a, b in zip(sys.meta_path, expected)) and
          len(sys.path) == len(snapshot["original_sys_path"]) and
          all(a is b for a, b in zip(sys.path, snapshot["original_sys_path"])),
          "LOCAL_SOURCE_PEER_ORIGINAL_FINDER_SYS_PATH_ORDER_DRIFT")
    _need(not any(name in vars(boundary) for name in ("find_spec", "audit", "attach", "detach")),
          "LOCAL_SOURCE_PEER_BOUNDARY_INSTANCE_CALLBACK_REFUSED")
    _need(boundary.active is active and boundary.installed is active,
          "LOCAL_SOURCE_PEER_ORIGINAL_BOUNDARY_ATTACH_DETACH_DRIFT")


def require_original_finite_source_peer_join_v1(original_capsule, *, original_peer_credential=None,
        original_source_session=None):
    record = _finite_source_peer_record(original_capsule)
    try:
        _missing(original_peer_credential is not None and original_source_session is not None,
                 "LOCAL_SOURCE_PEER_ORIGINAL_ROOT_AND_SESSION_NOT_DELIVERED")
        binding = record["peer_binding"]
        _need(type(binding) is dict and original_peer_credential is binding["capsule"] and
              record["source_session"] is None and record["phase"] == "SOURCE_HELD_UNBOUND",
              "LOCAL_SOURCE_PEER_EXACT_UNCONSUMED_P_SEED_PAIR_REQUIRED")
        frame = sys._getframe(1)
        producer = binding["producer_namespace"]["prepare_original_root_mas_pre_role_source_pair_v1"]
        _need(frame.f_globals is binding["producer_namespace"] and frame.f_code is producer.__code__ and
              frame.f_locals.get("mas_capsule") is original_capsule and
              frame.f_locals.get("session") is original_source_session,
              "LOCAL_SOURCE_PEER_ORIGINAL_P_JOIN_FRAME_REQUIRED")
        _finite_source_peer_seed_same(binding)
        replay_original_finite_source_peer_local_v1(original_capsule)
        record["source_session"] = original_source_session
        row = _finite_source_peer_session(record)
        _need(row["root_bound"] and not row["mas_bound"] and row["phase"] == "SOURCE_HELD_UNBOUND",
              "LOCAL_SOURCE_PEER_ORIGINAL_ROOT_BIND_PRECEDES_MAS")
        advance = _finite_source_peer_kernel_function(binding, "advance_original_finite_source_session_v1")
        observed = advance(original_source_session, original_owner_capsule=original_capsule, original_event="BIND_MAS")
        _need(observed["phase"] == "PEER_BOUND", "LOCAL_SOURCE_PEER_ORIGINAL_MUTUAL_BIND_NOT_RETURNED")
        record["phase"] = "PEER_BOUND"
        _finite_source_peer_kernel_function(binding, "replay_original_joint_source_checkpoint_v1")(original_source_session)
        return None
    except BaseException as error:
        if record["first"] is None:
            record["first"] = error
        elif error is not record["first"]:
            record["secondary"].append(error)
        if record["phase"] != "CLOSED":
            record["phase"] = "FAILED_RETAINED"
        raise record["first"]

def _finite_source_peer_kernel_function(binding, name):
    _finite_source_peer_root_binding_same(binding)
    _need(name in binding["functions"], "LOCAL_SOURCE_PEER_UNSELECTED_KERNEL_FUNCTION")
    return binding["functions"][name][0]


def _finite_source_peer_seed_binding(custody, seed, frame):
    # P calls this factory directly. Its exact executable Code is held by the
    # same original K owner; a caller dictionary cannot establish this frame.
    binding = _finite_source_peer_root_binding(frame.f_locals.get("root_capsule"))
    owner, namespace = binding["owner"], frame.f_globals
    name = namespace.get("__name__")
    producer = owner._modules.get(name) if type(name) is str else None
    _need(type(producer) is ModuleType and vars(producer) is namespace and
          sys.modules.get(name) is producer and name in owner._sources and
          owner._sources[name]["repository_path"] == "docs/framework/control_state/publisher_bootstrap.py",
          "LOCAL_SOURCE_PEER_ORIGINAL_OWNING_P_REQUIRED")
    function = namespace.get("prepare_original_root_mas_pre_role_source_pair_v1")
    top = owner._code[name]
    _need(type(function) is FunctionType and function.__globals__ is namespace and
          function.__code__ is frame.f_code and
          any(function.__code__ is code for code in _finite_source_peer_code_tree(top)) and
          frame.f_locals.get("original_mas_custody") is custody and
          frame.f_locals.get("seed") is seed and frame.f_locals.get("source") is sys.modules[OWN_MODULE],
          "LOCAL_SOURCE_PEER_ORIGINAL_P_FACTORY_FRAME_REQUIRED")
    raw = owner._raw[owner._sources[name]["member"]]
    member = owner._members[owner._sources[name]["member"]]
    _need(_pin(raw) == (member["bytes"], member["sha256"]) and
          _catalog._code_state(top) == _catalog._code_state(compile(raw, producer.__file__, "exec", dont_inherit=True)),
          "LOCAL_SOURCE_PEER_ORIGINAL_P_HELD_CODE_RAW_REQUIRED")
    exports = _finite_source_peer_kernel_function(binding, "_finite_peer_exports")(producer, top)
    cls, registry = namespace.get("_OriginalB0SourceSeed"), namespace.get("_ORIGINAL_B0_SOURCE_SEEDS")
    _need(type(cls) is type and type(seed) is cls and type(registry) is dict,
          "LOCAL_SOURCE_PEER_ORIGINAL_P_SEED_CLASS_REQUIRED")
    record = registry.get(id(seed))
    _need(type(record) is dict and record.get("original") is seed and
          record.get("root_owner") is owner and record.get("original_root_capsule") is binding["capsule"],
          "LOCAL_SOURCE_PEER_ORIGINAL_P_PRIVATE_SEED_REQUIRED")
    reader = namespace.get("original_b0_source_seed_read_face_v1")
    _need(type(reader) is FunctionType and reader.__globals__ is namespace and
          any(reader.__code__ is code for code in _finite_source_peer_code_tree(top)),
          "LOCAL_SOURCE_PEER_ORIGINAL_P_SEED_READER_REQUIRED")
    binding.update(seed=seed, producer=producer, producer_namespace=namespace,
        producer_exports=exports, seed_registry=registry, seed_record=record,
        seed_reader=(reader, reader.__code__, namespace))
    face = reader(seed)
    _need(type(face) is tuple and len(face) == 7 and face[0] is binding["capsule"] and
          face[1] is owner and face[2] is record["original_owner"] and
          type(face[3]) is bytes and face[3] == custody.parsed.raw and
          face[4] is record["bootstrap_rows"] and face[5] is record["source_plan"] and
          face[6] is record["namespace_plan"], "LOCAL_SOURCE_PEER_ORIGINAL_SEED_READ_FACE_JOIN")
    binding["seed_face"] = face
    return binding


def _finite_source_peer_seed_same(binding):
    _finite_source_peer_root_binding_same(binding)
    namespace = binding["producer_namespace"]
    _need(vars(binding["producer"]) is namespace and
          namespace.get("_ORIGINAL_B0_SOURCE_SEEDS") is binding["seed_registry"] and
          binding["seed_registry"].get(id(binding["seed"])) is binding["seed_record"],
          "LOCAL_SOURCE_PEER_ORIGINAL_SEED_REGISTRY_DRIFT")
    _finite_source_peer_kernel_function(binding, "_finite_peer_exports_same")(
        binding["producer"], binding["producer_exports"])
    reader, code, globals_ = binding["seed_reader"]
    _need(namespace.get("original_b0_source_seed_read_face_v1") is reader and
          reader.__code__ is code and reader.__globals__ is globals_ is namespace,
          "LOCAL_SOURCE_PEER_ORIGINAL_SEED_READER_DRIFT")
    current = reader(binding["seed"])
    _need(type(current) is tuple and len(current) == 7 and
          all(a is b for a, b in zip(current, binding["seed_face"])),
          "LOCAL_SOURCE_PEER_ORIGINAL_SEED_FACE_IDENTITY_DRIFT")


def _finite_source_peer_session(record, *, observe_failed=False):
    binding, session = record["peer_binding"], record.get("source_session")
    _need(type(binding) is dict and session is not None,
          "LOCAL_SOURCE_PEER_ORIGINAL_BOUND_SESSION_REQUIRED")
    function = _finite_source_peer_kernel_function(binding, "_finite_session_record")
    row = function(session, observe_failed=observe_failed)
    _need(row["original"] is session and row["root_capsule"] is binding["capsule"] and
          row["root_record"] is binding["record"] and row["mas_capsule"] is record["original"] and
          row["mas_record"] is record and row["mas_owner"] is record["snapshot"]["physical_owner"] and
          row["seed"] is record["snapshot"]["original_source_seed"] and
          row["seed_record"] is binding["seed_record"] and row["mas_boundary"] is record["boundary"],
          "LOCAL_SOURCE_PEER_ORIGINAL_SESSION_PAIR_IDENTITY_DRIFT")
    _finite_source_peer_kernel_function(binding, "_finite_session_accepting_record")(
        row["accepting"]["original"], binding["record"], binding["seed"])
    return row


def _finite_source_peer_native_selection(custody, name, selected):
    LocalClosureCustody.replay(custody)
    states = tuple(custody.physical._states)
    directories = {state["pin"]["id"]: state for state in states if state["directory"]}
    namespace = tuple(item for item in _FIXED_NAMESPACE_ANCHORS if item[0] == name)
    if namespace:
        _need(len(namespace) == 1, "LOCAL_SOURCE_PEER_ONE_NAMESPACE_ANCHOR")
        member, physical, _ = selected[namespace[0][1]]
        origin = _namespace_origin(selected, name)
    else:
        member, physical, _ = selected[name]
        origin = physical["physical_pin"]["path"]
    files = tuple(state for state in states if not state["directory"] and state["pin"] is physical["physical_pin"])
    _need(len(files) == 1, "LOCAL_SOURCE_PEER_ORIGINAL_NATIVE_FILE_STATE")
    file = files[0]
    ancestors = tuple(directories[key] for key in file["pin"]["ancestor_ids"])
    identity_state = file
    if namespace:
        found = tuple(state for state in ancestors if state["pin"]["path"] == origin)
        _need(len(found) == 1, "LOCAL_SOURCE_PEER_ORIGINAL_NAMESPACE_NATIVE_DIRECTORY")
        identity_state = found[0]
    for state in (file,) + ancestors:
        _need(state["acquired"] is True and state["unknown"] is False and state["disposed"] is False and
              state["handle"] is state["raw_open_result"] and type(state["first_observation"]) is tuple and
              len(state["first_observation"]) == 11 and state["first_observation"] == state["last_observation"],
              "LOCAL_SOURCE_PEER_ORIGINAL_NATIVE_OBSERVATION_DRIFT")
    identity = identity_state["first_observation"]
    ancestry = tuple(state["first_observation"] for state in ancestors)
    if namespace:
        return dict(kind="namespace_directory", physical_origin=origin, physical_identity=identity,
            ancestors=ancestry, anchor_member_id=member["member_id"], anchor_relative_path=member["relative_path"])
    return dict(bytes=member["bytes"], sha256=member["sha256"], physical_identity=identity, ancestors=ancestry)


def _finite_source_peer_session_row(loader, name, module, code, state):
    record = _finite_source_peer_record(loader._source_peer_capsule)
    _finite_source_peer_session(record)
    namespace = name in {row[0] for row in _FIXED_NAMESPACE_ANCHORS}
    selection = _finite_source_peer_native_selection(loader._custody, name, loader._selected)
    if namespace:
        member, raw, origin = None, None, selection["physical_origin"]
    else:
        member, physical, raw = loader._selected[name]
        origin = physical["physical_pin"]["path"]
    exports = () if state == "executing" or namespace else loader._exports[name]
    seals = None if state == "executing" or namespace else _finite_source_peer_kernel_function(
        record["peer_binding"], "_finite_peer_export_objects")(module)
    return dict(kind="namespace" if namespace else "mas_installed_source", names=(name,),
        original_module=module, original_namespace=vars(module), original_spec=module.__spec__,
        original_loader=module.__loader__, physical_origin=origin,
        member_id=None if namespace else member["member_id"], original_member_selection=selection,
        original_raw=raw, original_physical_owner=loader._custody.physical, original_top_code=code,
        actual_export_objects=tuple((key, "function" if type(value) is FunctionType else
            "class" if type(value) is type else "object", value) for key, value in exports),
        original_export_seals=seals, source_state=state)


def _finite_source_peer_runtime_partition(record):
    row = _finite_source_peer_session(record)
    binding = record["peer_binding"]
    _finite_source_peer_kernel_function(binding, "replay_original_joint_source_checkpoint_v1")(row["original"])
    cache = _finite_source_peer_kernel_function(binding, "_native_cache_session_v1")(row)
    excluded = dict(cache["objects"])
    for own in binding["snapshot"]["rows"]:
        for name in own["names"]:
            _need(name not in excluded or excluded[name] is own["module"], "LOCAL_SOURCE_PEER_RUNTIME_PARTITION_COLLISION")
            excluded[name] = own["module"]
    _need(all(sys.modules.get(name) is module for name, module in excluded.items()),
          "LOCAL_SOURCE_PEER_RUNTIME_PARTITION_ORIGINAL_OBJECT_DRIFT")
    return excluded


def _finite_source_peer_local_failure(loader, error):
    if loader._first is None:
        loader._first = error
    elif error is not loader._first and not any(error is old for old in loader._secondary):
        loader._secondary.append(error)
    record = _FINITE_SOURCE_PEER_OBJECT_SEALS.registry.get(id(loader._source_peer_capsule))
    if type(record) is dict and record.get("original") is loader._source_peer_capsule:
        if record["first"] is None:
            record["first"] = loader._first
        elif loader._first is not record["first"]:
            loader._first = record["first"]
        if record["phase"] != "CLOSED":
            record["phase"] = "FAILED_RETAINED"
    return record


class InstalledSourceLoader:
    """One held-byte Source load attempt; original closure remains borrowed."""
    def __init__(self, *, original_custody, original_same_process_peer_source_capsule=None):
        _need(type(self) is InstalledSourceLoader, "LOCAL_LOADER_GENUINE_CLASS_REQUIRED")
        self._catalog_binding = _catalog_guard_binding()
        self._custody = original_custody
        self._selected = _members(original_custody)
        self._plan = _plan()
        self._modules = {}
        self._exports = {}
        self._namespace_modules = {}
        self._family_partial_modules = ()
        self._loaded_order = []
        self._partial_name = None
        self._partial_module = None
        self._boundary = _FiniteImportBoundary()
        self._source_peer_capsule = None
        self._started = False
        self._completed = False
        self._closed = False
        self._first = None
        self._secondary = []
        self._runtime_before = None
        self._runtime_after = None
        self._physical_return = None
        for name in BOOTSTRAP_MODULES:
            module = sys.modules.get(name)
            _missing(type(module) is ModuleType,
                     "LOCAL_LOADER_GENUINE_BOOTSTRAP_MODULE_NOT_DELIVERED")
            exports = _guard(original_custody, self._selected, name, module, self._catalog_binding)
            self._modules[name], self._exports[name] = module, exports
        _need(sys.modules.get(OWN_MODULE) is sys.modules.get(__name__) and __name__ == OWN_MODULE,
              "LOCAL_LOADER_GENUINE_OWNING_MODULE_NAME_REQUIRED")
        if original_same_process_peer_source_capsule is not None:
            attempt = _FINITE_SOURCE_PEER_OBJECT_SEALS.registry.get(("original_owner_attempt", id(original_custody)))
            _missing(type(attempt) is dict and attempt["capsule"] is not None,
                     "LOCAL_SOURCE_PEER_ORIGINAL_P_PREPARED_CAPSULE_REQUIRED")
            capsule = attempt["capsule"]
            record = _finite_source_peer_record(capsule)
            self._source_peer_capsule = capsule
            self._boundary = record["boundary"]
            _need(record["original_loader"] is None and record["phase"] == "PEER_BOUND" and
                  record["peer_binding"]["capsule"] is original_same_process_peer_source_capsule,
                  "LOCAL_SOURCE_PEER_ORIGINAL_UNCONSUMED_LOADER_BOUND_PAIR_REQUIRED")
            _finite_source_peer_session(record)
            record["original_loader"] = self
            self._boundary.original_peer_record = record
            _finite_source_peer_kernel_function(record["peer_binding"],
                "replay_original_joint_source_checkpoint_v1")(record["source_session"])
        self._runtime_before = _runtime_observations(original_custody,
            _original_peer_record=None if self._source_peer_capsule is None else
                _finite_source_peer_record(self._source_peer_capsule))
    def _same(self):
        _need(type(self) is InstalledSourceLoader, "LOCAL_LOADER_ORIGINAL_CLASS_DRIFT")
        _catalog_guard_same(self._catalog_binding)
        _need(type(self._custody) is LocalClosureCustody,
              "LOCAL_LOADER_ORIGINAL_CUSTODY_DRIFT")
        selected = _members(self._custody)
        _need(tuple(selected) == tuple(self._selected) and all(
            selected[name][0] is self._selected[name][0] and
            selected[name][1] is self._selected[name][1] and
            selected[name][2] is self._selected[name][2]
            for name in selected), "LOCAL_LOADER_ORIGINAL_SELECTION_IDENTITY_DRIFT")
        for name, module in tuple(self._namespace_modules.items()):
            _namespace_guard(self._custody, selected, name, module, self._catalog_binding)
        for name, module in tuple(self._modules.items()):
            exports = _guard(self._custody, selected, name, module, self._catalog_binding)
            _need(len(exports) == len(self._exports[name]) and all(
                a[0] == b[0] and a[1] is b[1]
                for a, b in zip(exports, self._exports[name])),
                "LOCAL_LOADER_ORIGINAL_EXPORT_IDENTITY_DRIFT")
        return selected
    def _runtime_replay(self):
        _catalog_guard_same(self._catalog_binding)
        current = _runtime_observations(self._custody,
            _original_peer_record=None if self._source_peer_capsule is None else
                _finite_source_peer_record(self._source_peer_capsule))
        by_key = {row[0]: row for row in current}
        for original in self._runtime_before:
            _need(original[0] in by_key, "LOCAL_LOADER_RUNTIME_MODULE_REMOVED")
            actual = by_key[original[0]]
            _need(actual[1] is original[1] and actual[2] is original[2] and
                  actual[3:5] == original[3:5] and actual[5] is original[5] and
                  actual[6:8] == original[6:8] and
                  (actual[8] is None and original[8] is None or
                   actual[8] is not None and original[8] is not None and
                   actual[8][0] == original[8][0] and actual[8][1] is original[8][1] and
                   actual[8][2:] == original[8][2:]),
                  "LOCAL_LOADER_RUNTIME_ORIGIN_IDENTITY_DRIFT")
        original_keys = {row[0] for row in self._runtime_before}
        _need(all(row[0] in original_keys or row[7] in ("built-in", "frozen")
                  for row in current),
              "LOCAL_LOADER_UNDECLARED_NEW_FILE_RUNTIME_MODULE")
        self._runtime_after = current
        return current
    def _load_namespace(self, name):
        _catalog_guard_same(self._catalog_binding)
        expected = _namespace_origin(self._selected, name)
        existing = sys.modules.get(name)
        if existing is not None:
            _namespace_guard(self._custody, self._selected, name, existing,
                             self._catalog_binding)
            _need(name not in self._namespace_modules or
                  self._namespace_modules[name] is existing,
                  "LOCAL_LOADER_ORIGINAL_NAMESPACE_DRIFT")
            self._namespace_modules[name] = existing
            return
        parent_name, _, leaf = name.rpartition(".")
        parent = sys.modules.get(parent_name) if parent_name else None
        if parent_name:
            _need(parent_name in self._namespace_modules,
                  "LOCAL_LOADER_NAMESPACE_PARENT_NOT_LOADED")
            _namespace_guard(self._custody, self._selected, parent_name, parent,
                             self._catalog_binding)
            _need(leaf not in vars(parent), "LOCAL_LOADER_NAMESPACE_CHILD_CONFLICT")
            search_path = vars(parent)["__path__"]
        else:
            # One actual parent directory of the fixed held Source anchor.
            search_path = [ntpath.dirname(expected)]
        spec = importlib.machinery.PathFinder.find_spec(name, search_path)
        _need(type(spec) is importlib.machinery.ModuleSpec and
              spec.loader is None and spec.origin is None and not spec.has_location and
              spec.name == name and type(spec.submodule_search_locations) is _NamespacePath,
              "LOCAL_LOADER_PATHFINDER_GENUINE_NAMESPACE_SPEC_REQUIRED")
        locations = tuple(spec.submodule_search_locations)
        _need(len(locations) == 1 and type(locations[0]) is str and
              _path(locations[0]) == _path(expected),
              "LOCAL_LOADER_FIXED_NAMESPACE_DIRECTORY_JOIN")
        module = importlib.util.module_from_spec(spec)
        _need(type(module) is ModuleType and vars(module).get("__spec__") is spec and
              type(spec.loader) is importlib.machinery.NamespaceLoader,
              "LOCAL_LOADER_STANDARD_NAMESPACE_MODULE_REQUIRED")
        if self._source_peer_capsule is not None:
            record = _finite_source_peer_record(self._source_peer_capsule)
            advance = _finite_source_peer_kernel_function(record["peer_binding"], "advance_original_finite_source_session_v1")
            advance(record["source_session"], original_owner_capsule=self._source_peer_capsule,
                original_event="STAGE_SOURCE", original_rows=(_finite_source_peer_session_row(self, name, module, None, "executing"),))
        sys.modules[name] = module
        if self._source_peer_capsule is not None:
            observe = _finite_source_peer_kernel_function(record["peer_binding"], "_finite_session_observe_publication_v1")
            observe(record["source_session"], original_module=module)
        if parent is not None:
            _need(leaf not in vars(parent), "LOCAL_LOADER_NAMESPACE_PARENT_DRIFT")
            setattr(parent, leaf, module)
        _namespace_guard(self._custody, self._selected, name, module,
                         self._catalog_binding)
        self._namespace_modules[name] = module
        if self._source_peer_capsule is not None:
            advance(record["source_session"], original_owner_capsule=self._source_peer_capsule,
                original_event="COMMIT_SOURCE", original_rows=(_finite_source_peer_session_row(self, name, module, None, "committed"),))
    def _held_source_module(self, name):
        _catalog_guard_same(self._catalog_binding)
        _need(type(name) is str and name in self._selected,
              "LOCAL_LOADER_SELECTED_ORIGINAL_SOURCE_REQUIRED")
        row, physical, raw = self._selected[name]
        filename = physical["physical_pin"]["path"]
        _need(self._custody.member_raw(row["member_id"]) is raw and
              _pin(raw) == (row["bytes"], row["sha256"]),
              "LOCAL_LOADER_ORIGINAL_SOURCE_BEFORE_COMPILE")
        is_package = row["relative_path"].endswith("/__init__.py")
        loader = importlib.machinery.SourceFileLoader(name, filename)
        spec = importlib.util.spec_from_file_location(
            name, filename, loader=loader,
            submodule_search_locations=[ntpath.dirname(filename)] if is_package else None)
        _need(type(loader) is importlib.machinery.SourceFileLoader and
              type(spec) is importlib.machinery.ModuleSpec and spec.loader is loader and
              spec.name == name and _path(spec.origin) == _path(filename),
              "LOCAL_LOADER_GENUINE_FILESPEC_REQUIRED")
        module = importlib.util.module_from_spec(spec)
        _need(type(module) is ModuleType and vars(module)["__spec__"] is spec,
              "LOCAL_LOADER_GENUINE_MODULE_FROM_SPEC_REQUIRED")
        code = compile(raw, filename, "exec", dont_inherit=True)
        return module, spec, code
    def _load_source_c_initialization_family(self):
        package_name, child_name = _SOURCE_C_INITIALIZATION_FAMILY
        existing = tuple(sys.modules.get(name) for name in _SOURCE_C_INITIALIZATION_FAMILY)
        if any(module is not None for module in existing):
            _need(all(type(module) is ModuleType for module in existing),
                  "LOCAL_LOADER_INCOMPLETE_SOURCE_C_FAMILY_ALREADY_PRESENT")
            # Only a fully initialized original pair may be reused.
            for name, module in zip(_SOURCE_C_INITIALIZATION_FAMILY, existing):
                exports = _guard(self._custody, self._selected, name, module,
                                 self._catalog_binding)
                _need(name not in self._modules or self._modules[name] is module,
                      "LOCAL_LOADER_EXISTING_ORIGINAL_FAMILY_DRIFT")
                self._modules[name], self._exports[name] = module, exports
                if name not in self._loaded_order:
                    self._loaded_order.append(name)
            return
        parent_name, _, leaf = package_name.rpartition(".")
        parent = sys.modules.get(parent_name)
        _need(parent_name in self._namespace_modules,
              "LOCAL_LOADER_GENUINE_FAMILY_NAMESPACE_NOT_LOADED")
        _namespace_guard(self._custody, self._selected, parent_name, parent,
                         self._catalog_binding)
        _need(leaf not in vars(parent), "LOCAL_LOADER_FAMILY_PARENT_CHILD_CONFLICT")
        package, package_spec, package_code = self._held_source_module(package_name)
        child, child_spec, child_code = self._held_source_module(child_name)
        _need("canonical" not in vars(package),
              "LOCAL_LOADER_FAMILY_CHILD_NAME_CONFLICT")
        self._family_partial_modules = ((package_name, package), (child_name, child))
        self._partial_name, self._partial_module = package_name, package
        # Standard single-name import registration and real ModuleSpec state.
        # The original initializer imports this one original child. Both execute
        # held bytes; no importer may get_code/read a Source path as a fallback.
        package_spec._initializing = True
        child_spec._initializing = True
        if self._source_peer_capsule is not None:
            record = _finite_source_peer_record(self._source_peer_capsule)
            advance = _finite_source_peer_kernel_function(record["peer_binding"], "advance_original_finite_source_session_v1")
            advance(record["source_session"], original_owner_capsule=self._source_peer_capsule,
                original_event="STAGE_SOURCE", original_rows=(
                    _finite_source_peer_session_row(self, package_name, package, package_code, "executing"),
                    _finite_source_peer_session_row(self, child_name, child, child_code, "executing")))
        sys.modules[package_name] = package
        sys.modules[child_name] = child
        if self._source_peer_capsule is not None:
            observe = _finite_source_peer_kernel_function(record["peer_binding"], "_finite_session_observe_publication_v1")
            observe(record["source_session"], original_modules=(package, child))
        try:
            exec(child_code, vars(child))
            _need(sys.modules.get(package_name) is package and
                  sys.modules.get(child_name) is child and
                  vars(package).get("__spec__") is package_spec and
                  vars(child).get("__spec__") is child_spec and
                  "canonical" not in vars(package),
                  "LOCAL_LOADER_ORIGINAL_FAMILY_REGISTRATION_DRIFT")
            setattr(package, "canonical", child)
            child_spec._initializing = False
            exec(package_code, vars(package))
            _need(sys.modules.get(package_name) is package and
                  sys.modules.get(child_name) is child and
                  vars(package).get("canonical") is child and
                  leaf not in vars(parent),
                  "LOCAL_LOADER_ORIGINAL_FAMILY_INITIALIZATION_DRIFT")
            setattr(parent, leaf, package)
        finally:
            package_spec._initializing = False
            child_spec._initializing = False
        # Correspondence of both original Sources/reexports/parents is checked
        # only after the genuine initializer has completed. No partial baseline.
        for name, module in self._family_partial_modules:
            exports = _guard(self._custody, self._selected, name, module,
                             self._catalog_binding)
            self._modules[name], self._exports[name] = module, exports
            self._loaded_order.append(name)
        self._family_partial_modules = ()
        self._partial_name, self._partial_module = None, None
        if self._source_peer_capsule is not None:
            advance(record["source_session"], original_owner_capsule=self._source_peer_capsule,
                original_event="COMMIT_SOURCE", original_rows=(
                    _finite_source_peer_session_row(self, package_name, package, package_code, "committed"),
                    _finite_source_peer_session_row(self, child_name, child, child_code, "committed")))
    def _load_one(self, name):
        _catalog_guard_same(self._catalog_binding)
        if name in {row[0] for row in _FIXED_NAMESPACE_ANCHORS}:
            self._load_namespace(name)
            return
        if name in _SOURCE_C_INITIALIZATION_FAMILY:
            self._load_source_c_initialization_family()
            return
        existing = sys.modules.get(name)
        if existing is not None:
            exports = _guard(self._custody, self._selected, name, existing,
                             self._catalog_binding)
            _need(name not in self._modules or self._modules[name] is existing,
                  "LOCAL_LOADER_EXISTING_ORIGINAL_MODULE_DRIFT")
            self._modules[name], self._exports[name] = existing, exports
            if name not in self._loaded_order:
                self._loaded_order.append(name)
            return
        parent_name, _, child_name = name.rpartition(".")
        parent = sys.modules.get(parent_name) if parent_name else None
        if parent_name:
            if parent_name in self._namespace_modules:
                _namespace_guard(self._custody, self._selected, parent_name, parent,
                                 self._catalog_binding)
            else:
                _missing(type(parent) is ModuleType and parent_name in self._modules,
                         "LOCAL_LOADER_GENUINE_PARENT_NOT_LOADED")
                _guard(self._custody, self._selected, parent_name, parent,
                       self._catalog_binding)
            _need(child_name not in vars(parent), "LOCAL_LOADER_PARENT_CHILD_NAME_CONFLICT")
        module, spec, code = self._held_source_module(name)
        self._partial_name, self._partial_module = name, module
        # This is normal single-name import registration. No aliases,
        # __package__ patch, fake empty parent or old module dict rewrite.
        if self._source_peer_capsule is not None:
            record = _finite_source_peer_record(self._source_peer_capsule)
            advance = _finite_source_peer_kernel_function(record["peer_binding"], "advance_original_finite_source_session_v1")
            advance(record["source_session"], original_owner_capsule=self._source_peer_capsule,
                original_event="STAGE_SOURCE", original_rows=(_finite_source_peer_session_row(self, name, module, code, "executing"),))
        sys.modules[name] = module
        if self._source_peer_capsule is not None:
            observe = _finite_source_peer_kernel_function(record["peer_binding"], "_finite_session_observe_publication_v1")
            observe(record["source_session"], original_module=module)
        exec(code, vars(module))
        if parent is not None:
            _need(child_name not in vars(parent), "LOCAL_LOADER_PARENT_CHILD_CHANGED_DURING_EXEC")
            setattr(parent, child_name, module)
        exports = _guard(self._custody, self._selected, name, module, self._catalog_binding)
        self._modules[name], self._exports[name] = module, exports
        self._loaded_order.append(name)
        self._partial_name, self._partial_module = None, None
        if self._source_peer_capsule is not None:
            advance(record["source_session"], original_owner_capsule=self._source_peer_capsule,
                original_event="COMMIT_SOURCE", original_rows=(_finite_source_peer_session_row(self, name, module, code, "committed"),))
    def load_source_engineering_v1(self):
        """Load the finite original Source set with original P/K checkpoints."""
        self._same()
        _need(not self._started and not self._closed, "LOCAL_LOADER_ONE_ATTEMPT_OR_ALREADY_CLOSED")
        self._started = True
        record = None if self._source_peer_capsule is None else _finite_source_peer_record(self._source_peer_capsule)
        advance = None
        try:
            _external_runtime_requirements(self._runtime_replay())
            if record is not None:
                advance = _finite_source_peer_kernel_function(record["peer_binding"], "advance_original_finite_source_session_v1")
                advance(record["source_session"], original_owner_capsule=self._source_peer_capsule, original_event="BEGIN_MAS_LOAD")
                record["phase"] = "SOURCE_LOAD_ACTIVE"
            self._boundary.attach()
            for name in self._plan:
                self._load_one(name)
            self._same()
            self._runtime_replay()
        except BaseException as error:
            _finite_source_peer_local_failure(self, error)
            if record is not None and advance is not None:
                try:
                    advance(record["source_session"], original_owner_capsule=self._source_peer_capsule,
                        original_event="RECORD_FAILURE", original_rows=(self._first,))
                except BaseException as secondary:
                    _finite_source_peer_local_failure(self, secondary)
        finally:
            try:
                self._boundary.detach()
                if record is not None and self._first is None:
                    advance(record["source_session"], original_owner_capsule=self._source_peer_capsule,
                        original_event="DETACH_MAS_BOUNDARY")
            except BaseException as error:
                _finite_source_peer_local_failure(self, error)
            try:
                _catalog_guard_same(self._catalog_binding)
                self._physical_return = self._custody.replay()
            except BaseException as error:
                _finite_source_peer_local_failure(self, error)
        if self._first is None and record is not None:
            try:
                observed = advance(record["source_session"], original_owner_capsule=self._source_peer_capsule,
                    original_event="SEAL_SOURCE")
                _need(observed["phase"] == "SOURCE_SEALED_NOT_QUALIFIED", "LOCAL_SOURCE_PEER_ORIGINAL_COMPLETE_SOURCE_SEAL")
                record["phase"] = "SOURCE_SEALED_NOT_QUALIFIED"
                _finite_source_peer_kernel_function(record["peer_binding"], "replay_original_joint_source_checkpoint_v1")(record["source_session"])
            except BaseException as error:
                _finite_source_peer_local_failure(self, error)
        if self._first is not None:
            if record is not None and advance is not None:
                try:
                    advance(record["source_session"], original_owner_capsule=self._source_peer_capsule,
                        original_event="RECORD_FAILURE", original_rows=(self._first,))
                except BaseException as error:
                    _finite_source_peer_local_failure(self, error)
            self._completed = False
            _remember(self._first, self)
            raise self._first
        self._completed = True
        return self.observation_v1()
    def replay(self):
        self._same()
        self._runtime_replay()
        _catalog_guard_same(self._catalog_binding)
        return self._custody.replay()
    def module(self, logical_module):
        _need(type(self) is InstalledSourceLoader, "LOCAL_LOADER_ORIGINAL_CLASS_DRIFT")
        _need(type(logical_module) is str and self._completed and not self._closed and
              logical_module in self._modules, "LOCAL_LOADER_COMPLETED_FIXED_MODULE_REQUIRED")
        self.replay()
        return self._modules[logical_module]
    def exports(self, logical_module):
        _need(type(self) is InstalledSourceLoader, "LOCAL_LOADER_ORIGINAL_CLASS_DRIFT")
        self.module(logical_module)
        return self._exports[logical_module]
    def observation_v1(self):
        _need(type(self) is InstalledSourceLoader, "LOCAL_LOADER_ORIGINAL_CLASS_DRIFT")
        return {
            "schema_version": SCHEMA_VERSION,
            "status": "HELD_SOURCE_ENGINEERING_LOAD_COMPLETED" if self._completed
                      else "FAILED" if self._first is not None else "NOT_RUN",
            "load_attempted": self._started,
            "completed": self._completed,
            "closed": self._closed,
            "actual_loaded_module_count": len(self._loaded_order),
            "actual_loaded_modules": tuple(self._loaded_order),
            "actual_loaded_namespace_count": len(self._namespace_modules),
            "actual_loaded_namespace_names": tuple(self._namespace_modules),
            "partial_family_names": tuple(name for name, module in self._family_partial_modules),
            "fixed_Source_member_count": len(_SOURCE_ROWS) + 1,
            "physical_owner_borrowed": True,
            "physical_owner_closed_by_loader": False,
            "file_backed_runtime_reimports": 0,
            "runtime_origin_observation_count": None if self._runtime_after is None
                                               else len(self._runtime_after),
            "runtime_qualification": "NOT_ESTABLISHED_BY_SOURCE_LOADER",
            "native_dependency_graph": "UNOBSERVED_BY_SOURCE_LOADER",
            "same_process_peer_source_interface": "ORIGINAL_P_SEED_K_SESSION_SOURCE_ONLY",
            "same_process_peer_source_phase": None if self._source_peer_capsule is None else
                _FINITE_SOURCE_PEER_OBJECT_SEALS.registry[id(self._source_peer_capsule)]["phase"],
            "same_process_peer_source_capsule_supplied": self._source_peer_capsule is not None,
            "external_import_requirements": _EXTERNAL_IMPORT_REQUIREMENTS,
            "external_runtime_delivery": EXTERNAL_RUNTIME_DELIVERY_STATE,
            "production_provisioning_producer": PRODUCTION_PRODUCER_STATE,
            "store_constructed_by_loader": False,
            "business_export_invocations": 0,
            "no_grants": dict(NO_GRANTS),
            "first": self._first,
            "secondary": tuple(self._secondary),
        }
    def close(self, original_first_cause=None):
        """Settle this boundary once; parent closes the original custody owner."""
        _need(type(self) is InstalledSourceLoader, "LOCAL_LOADER_ORIGINAL_CLASS_DRIFT")
        _need(original_first_cause is None or isinstance(original_first_cause, BaseException),
              "LOCAL_LOADER_ORIGINAL_FIRST_CAUSE_REQUIRED")
        if self._closed:
            return self.observation_v1()
        if self._first is None:
            self._first = original_first_cause
        elif original_first_cause is not None and original_first_cause is not self._first:
            self._secondary.append(original_first_cause)
        try:
            self._boundary.detach()
        except BaseException as error:
            if self._first is None:
                self._first = error
            else:
                self._secondary.append(error)
        try:
            self.replay()
        except BaseException as error:
            if self._first is None:
                self._first = error
            else:
                self._secondary.append(error)
        self._closed = not self._boundary.active and not self._boundary.installed
        if self._source_peer_capsule is not None and self._first is not None:
            record = _finite_source_peer_local_failure(self, self._first)
            try:
                advance, code, namespace = record["peer_binding"]["functions"]["advance_original_finite_source_session_v1"]
                # Cleanup may report an existing first cause, so do not require
                # a healthy Root record. Authenticate only the retained callee.
                if not (type(advance) is FunctionType and advance.__code__ is code and
                        advance.__globals__ is namespace is record["peer_binding"]["namespace"] and
                        namespace.get("advance_original_finite_source_session_v1") is advance):
                    raise LocalSourceLoadRefusal("LOCAL_SOURCE_PEER_CLEANUP_ORIGINAL_CALLEE_DRIFT")
                advance(record["source_session"], original_owner_capsule=self._source_peer_capsule,
                    original_event="RECORD_FAILURE", original_rows=(self._first,))
            except BaseException as error:
                _finite_source_peer_local_failure(self, error)
        if self._first is not None:
            _remember(self._first, self)
        return self.observation_v1()

# Actual original objects captured after this module's class body completes.
# Source seal/private registry establishes no native/runtime acceptance.
_FINITE_SOURCE_PEER_FUNCTION_SEALS = MappingProxyType({
    name: _finite_source_peer_seal_state(globals()[name])
    for name in ("_OriginalFiniteSourcePeerCapsule", "_FiniteImportBoundary", "InstalledSourceLoader",
        "_FiniteSourcePeerObjectSeals", "_finite_source_peer_seal_state", "_finite_source_peer_seal_same",
        "_need", "_missing", "_members", "_guard", "_catalog_guard_binding", "_catalog_guard_same",
        "_catalog_value_state", "_catalog_value_same", "_finite_source_peer_phase_next",
        "_finite_source_peer_check_originals", "_finite_source_peer_record",
        "_finite_source_peer_register", "_finite_source_peer_source_row", "_finite_source_peer_public_rows",
        "prepare_original_finite_source_peer_capsule_v1", "_finite_source_peer_replay_local",
        "replay_original_finite_source_peer_local_v1", "original_finite_source_peer_rows_v1",
        "original_finite_source_peer_status_v1", "_finite_source_peer_code_tree",
        "_finite_source_peer_root_binding", "_finite_source_peer_root_binding_same",
        "_finite_source_peer_import_surface", "require_original_finite_source_peer_join_v1",
        '_finite_source_peer_kernel_function', '_finite_source_peer_seed_binding', '_finite_source_peer_seed_same', '_finite_source_peer_session', '_finite_source_peer_native_selection', '_finite_source_peer_session_row', '_finite_source_peer_runtime_partition', '_finite_source_peer_local_failure')
})
_FINITE_SOURCE_PEER_OBJECT_SEALS = _FiniteSourcePeerObjectSeals(
    _FINITE_SOURCE_PEER_CAPSULES, _OriginalFiniteSourcePeerCapsule,
    _FINITE_SOURCE_PEER_PHASES, _FINITE_SOURCE_PEER_FUNCTION_SEALS,
)

# Fixed R4 installation layout; successor member hashes come from the explicitly selected manifest.
_LOCAL_NORMAL_SOURCE_MEMBERS = (('Source1', 'mas_installed_product', 'mas_installed_product/__init__.py'), ('Source2', 'mas_installed_product.backend', 'mas_installed_product/backend/__init__.py'), ('Source3', 'mas_installed_product.core', 'mas_installed_product/core/__init__.py'), ('Source4', 'mas_installed_product.installed_original_file_custody', 'mas_installed_product/installed_original_file_custody.py'), ('Source5', 'mas_installed_product.installed_package_closure', 'mas_installed_product/installed_package_closure.py'), ('Source6', 'mas_installed_product.local_application_authentication_r2', 'mas_installed_product/local_application_authentication_r2.py'), ('Source7', 'mas_installed_product.local_original_phase_inputs', 'mas_installed_product/local_original_phase_inputs.py'), ('Source8', 'mas_installed_product.local_original_phase_boundary', 'mas_installed_product/local_original_phase_boundary.py'), ('Source9', 'mas_installed_product.local_entry', 'mas_installed_product/local_entry.py'), ('Source10', 'mas_installed_product.local_owning_acceptance_verifier', 'mas_installed_product/local_owning_acceptance_verifier.py'), ('Source11', 'mas_installed_product.backend.application', 'mas_installed_product/backend/application.py'), ('Source12', 'mas_installed_product.backend.reviewed_material_store', 'mas_installed_product/backend/reviewed_material_store.py'), ('Source13', 'mas_installed_product.backend.first_wall_producer', 'mas_installed_product/backend/first_wall_producer.py'), ('Source14', 'mas_installed_product.backend.selected_env_calculation', 'mas_installed_product/backend/selected_env_calculation.py'), ('Source15', 'mas_installed_product.backend.mode_release_custody', 'mas_installed_product/backend/mode_release_custody.py'), ('Source16', 'mas_installed_product.backend.first_wall_request_candidate', 'mas_installed_product/backend/first_wall_request_candidate.py'), ('Source17', 'mas_installed_product.backend.first_wall_scientific_packet_consumer', 'mas_installed_product/backend/first_wall_scientific_packet_consumer.py'), ('Source18', 'mas_installed_product.backend.first_wall_application', 'mas_installed_product/backend/first_wall_application.py'), ('Source19', 'mas_installed_product.backend.first_wall_original_binding', 'mas_installed_product/backend/first_wall_original_binding.py'), ('Source20', 'mas_installed_product.backend.first_wall_owner_branch_body', 'mas_installed_product/backend/first_wall_owner_branch_body.py'), ('Source21', 'mas_installed_product.backend.path_a', 'mas_installed_product/backend/path_a.py'), ('Source22', 'mas_installed_product.backend.assessment_receipt_chain', 'mas_installed_product/backend/assessment_receipt_chain.py'), ('Source23', 'mas_installed_product.backend.candidate_semantics', 'mas_installed_product/backend/candidate_semantics.py'), ('Source24', 'mas_installed_product.backend.path_a_assessment_store', 'mas_installed_product/backend/path_a_assessment_store.py'), ('Source25', 'mas_installed_product.backend.production_custody', 'mas_installed_product/backend/production_custody.py'), ('Source26', 'mas_installed_product.core.area_fixed_spec', 'mas_installed_product/core/area_fixed_spec.py'), ('Source27', 'mas_installed_product.backend.seven_v1_3.store', 'mas_installed_product/backend/seven_v1_3/store.py'), ('Source28', 'mas_installed_product.backend.seven_v1_3.preimage', 'mas_installed_product/backend/seven_v1_3/preimage.py'), ('Source29', 'mas_installed_product.backend.first_wall_scientific_input_candidate', 'mas_installed_product/backend/first_wall_scientific_input_candidate.py'), ('Source30', 'mas_installed_product.backend.col_adopted_report', 'mas_installed_product/backend/col_adopted_report.py'), ('Source31', 'mas_installed_product.core.path_b_event_allocation', 'mas_installed_product/core/path_b_event_allocation.py'), ('Source32', 'mas_installed_product.backend.candidate_semantics_core', 'mas_installed_product/backend/candidate_semantics_core.py'), ('Source33', 'mas_installed_product.core.foundation_flooring_successor', 'mas_installed_product/core/foundation_flooring_successor.py'), ('Source34', 'mas_installed_product.backend.path_a_assessment', 'mas_installed_product/backend/path_a_assessment.py'), ('Source35', 'mas_installed_product.backend.seven_v1_3', 'mas_installed_product/backend/seven_v1_3/__init__.py'), ('Source36', 'mas_installed_product.backend.material_scientific_reader', 'mas_installed_product/backend/material_scientific_reader.py'), ('Source37', 'mas_installed_product.backend.scientific_intake', 'mas_installed_product/backend/scientific_intake.py'), ('Source38', 'mas_installed_product.backend.scientific_path_token_mapper', 'mas_installed_product/backend/scientific_path_token_mapper.py'), ('Source39', 'mas_installed_product.backend.env_r3_quantity_adapter', 'mas_installed_product/backend/env_r3_quantity_adapter.py'), ('Source40', 'mas_installed_product.local_offline_protocol_codec_source_proposed', 'mas_installed_product/local_offline_protocol_codec_source_proposed.py'), ('Source41', 'mas_installed_product.local_offline_trust_provisioner_source_proposed', 'mas_installed_product/local_offline_trust_provisioner_source_proposed.py'), ('Source42', 'mas_installed_product.local_original_credential_custodian', 'mas_installed_product/local_original_credential_custodian.py'), ('Source43', 'mas_installed_product.local_original_independent_custodian_intake', 'mas_installed_product/local_original_independent_custodian_intake.py'), ('Source44', 'mas_installed_product.local_original_independent_custodian_input_producer', 'mas_installed_product/local_original_independent_custodian_input_producer.py'), ('Source45', 'mas_installed_product.installed_source_loader', 'mas_installed_product/installed_source_loader.py'), ('Source46', 'mas_installed_product.local_original_store_continuity', 'mas_installed_product/local_original_store_continuity.py'), ('Source47', 'mas_installed_product.first_wall_method_producer_inner_validator', 'mas_installed_product/first_wall_method_producer_inner_validator.py'), ('Source48', 'mas_source_c_static_consumer', 'mas_source_c_static_consumer/__init__.py'), ('Source49', 'mas_source_c_static_consumer.source_c_static_material_source_profile_selection', 'mas_source_c_static_consumer/source_c_static_material_source_profile_selection.py'), ('Source50', 'mas_source_c_static_consumer.source_c_static_material_release_adapter', 'mas_source_c_static_consumer/source_c_static_material_release_adapter.py'), ('Source51', 'docs.framework.verify_formal_static_material_release', 'mas_source_c_static_consumer/root_source_family_copy_r1/docs/framework/verify_formal_static_material_release.py'), ('Source52', 'docs.framework.control_state.canonical', 'mas_source_c_static_consumer/root_source_family_copy_r1/docs/framework/control_state/canonical.py'), ('Source53', 'docs.framework.control_state', 'mas_source_c_static_consumer/root_source_family_copy_r1/docs/framework/control_state/__init__.py'), ('Source54', 'mas_installed_product.local_original_store_checkpoint', 'mas_installed_product/local_original_store_checkpoint.py'), ('Source55', 'mas_installed_product.local_original_store_readonly_inventory', 'mas_installed_product/local_original_store_readonly_inventory.py'), ('Source56', 'mas_installed_product.backend.shared_env_evaluator_candidate', 'mas_installed_product/backend/shared_env_evaluator_candidate.py'), ('Source57', 'mas_installed_product.backend.shared_env_entries_candidate', 'mas_installed_product/backend/shared_env_entries_candidate.py'), ('Source58', 'mas_installed_product.backend.unified_env_reader_candidate', 'mas_installed_product/backend/unified_env_reader_candidate.py'), ('Source59', 'mas_installed_product.backend.unified_env_request_candidate', 'mas_installed_product/backend/unified_env_request_candidate.py'), ('Source60', 'mas_installed_product.backend.unified_env_owner_acceptance', 'mas_installed_product/backend/unified_env_owner_acceptance.py'), ('Source61', 'mas_installed_product.backend.unified_env_store_coordinator_candidate', 'mas_installed_product/backend/unified_env_store_coordinator_candidate.py'), ('Source62', 'mas_installed_product.backend.unified_env_producer_candidate', 'mas_installed_product/backend/unified_env_producer_candidate.py'), ('Source63', 'mas_installed_product.backend.native_volume_source_adapter_r2', 'mas_installed_product/backend/native_volume_source_adapter_r2.py'), ('Source64', 'mas_installed_product.backend.unified_native_source_assembler_candidate', 'mas_installed_product/backend/unified_native_source_assembler_candidate.py'), ('Source65', 'mas_installed_product.backend.shared_source_exception_reader_candidate', 'mas_installed_product/backend/shared_source_exception_reader_candidate.py'), ('Source66', 'mas_installed_product.backend.retained_result_read_use_candidate', 'mas_installed_product/backend/retained_result_read_use_candidate.py'))
_LOCAL_NORMAL_DATA_MEMBERS = (('root_first_wall_fixed_method_producer_acceptance_inner_schema_r3', 'mas_installed_product/first_wall_fixed_method_producer_acceptance_inner.schema.json'), ('source_c_formal_static_schema', 'mas_source_c_static_consumer/root_source_family_copy_r1/docs/framework/formal_static_material_release_v1_0.schema.json'), ('source_c_envelope_schema', 'mas_source_c_static_consumer/root_source_family_copy_r1/docs/framework/construction_mode_release_envelope_v1_1.schema.json'), ('source_c_owner_handoff', 'mas_source_c_static_consumer/root_source_family_copy_r1/owner_handoff/ROOT_SEVEN_STATIC_SOURCE_FAMILY_AND_INDEPENDENT_EXPECTATIONS_HANDOFF_R1.json'), ('source_c_owner_expected', 'mas_source_c_static_consumer/root_source_family_copy_r1/owner_handoff/ROOT_SEVEN_STATIC_INDEPENDENT_EXPECTED_CONTEXT_DATA_R1.json'), ('unified_env_supplement_schema_source_candidate_r1', 'mas_installed_product/backend/unified_env_supplement.schema.json'), ('unified_env_request_schema_source_candidate_r1', 'mas_installed_product/backend/unified_env_request.schema.json'), ('unified_env_method_acceptance_schema_source_candidate_r1', 'mas_installed_product/backend/method_source_acceptance.schema.json'), ('unified_env_owner_execution_schema_source_candidate_r1', 'mas_installed_product/backend/owner_execution.schema.json'), ('unified_env_read_admission_schema_source_candidate_r1', 'mas_installed_product/backend/read_admission.schema.json'), ('retained_result_read_use_schema_source_candidate_r1', 'mas_installed_product/backend/retained_result_read_use.schema.json'), ('retained_result_read_nonrevocation_schema_source_candidate_r1', 'mas_installed_product/backend/retained_result_read_nonrevocation.schema.json'), ('local_project_read_use_binding_schema_source_candidate_r1', 'mas_installed_product/backend/local_project_read_use_binding.schema.json'), ('retained_result_read_admission_schema_source_candidate_r1', 'mas_installed_product/backend/retained_result_read_admission.schema.json'))
# Additive ordinary local installation API. Protected continuity exports above
# retain their original behavior; this API does not enter that private protocol.
# Public importlib documentation: https://docs.python.org/3/library/importlib.html
import importlib as _local_importlib
import importlib.metadata as _local_metadata
import json as _local_json
from pathlib import Path as _LocalPath


class LocalInstalledManifestError(ValueError):
    """An explicit local installation/version/member mismatch."""


def _local_manifest_check(condition, code):
    if not condition:
        raise LocalInstalledManifestError(code)


def _local_manifest_pairs(items):
    result = {}
    for key, value in items:
        _local_manifest_check(key not in result, "LOCAL_MANIFEST_DUPLICATE_KEY")
        result[key] = value
    return result


class LocalInstalledManifestImport:
    """Import explicitly installed MAS engineering Source with public Python APIs.

    The installer supplies the selected manifest hash/version and approved
    jsonschema version. These select software, never an admitted release, a
    scientific input, an original Store, or a runtime grant. Methods return the
    existing normal Python module/API; they never invoke its business operation.
    Initialize in the owning process's normal installation phase, before its
    concurrent application work. Standard import caches retain normal semantics.
    """

    def __init__(self, *, manifest_relative_path: str, manifest_sha256: str,
                 package_version: str, jsonschema_version: str):
        _local_manifest_check(type(manifest_relative_path) is str and
            _LocalPath(manifest_relative_path).name == manifest_relative_path and
            manifest_relative_path.endswith(".json") and
            ":" not in manifest_relative_path and "\\" not in manifest_relative_path,
            "LOCAL_MANIFEST_EXPLICIT_ADJACENT_FILENAME_REQUIRED")
        _local_manifest_check(type(manifest_sha256) is str and len(manifest_sha256) == 64 and
            all(c in "0123456789abcdef" for c in manifest_sha256),
            "LOCAL_MANIFEST_EXPLICIT_SHA256_REQUIRED")
        _local_manifest_check(type(package_version) is str and bool(package_version) and
            type(jsonschema_version) is str and bool(jsonschema_version),
            "LOCAL_MANIFEST_EXPLICIT_PACKAGE_AND_DEPENDENCY_VERSIONS_REQUIRED")
        # No caller code root or directory scan. Installation origin is this
        # Source's ordinary installed location, not an input's claimed metadata.
        root = _LocalPath(__file__).resolve().parent.parent
        raw = (root / manifest_relative_path).read_bytes()
        _local_manifest_check(hashlib.sha256(raw).hexdigest() == manifest_sha256,
            "LOCAL_MANIFEST_SHA256_MISMATCH")
        manifest = _local_json.loads(raw.decode("utf-8"), object_pairs_hook=_local_manifest_pairs)
        _local_manifest_check(type(manifest) is dict and
            manifest.get("schema_version") == "mas-local-package-closure/0.1-source-proposed" and
            manifest.get("package_id") == "mas_original_Source55_engineering" and
            manifest.get("package_version") == package_version and
            manifest.get("closure_kind") == "installed_application" and
            manifest.get("manifest_relative_path") == manifest_relative_path and
            manifest.get("profile") == {"id": "mas-local-installed-source", "version": "0.1-source-proposed"},
            "LOCAL_MANIFEST_SELECTED_PACKAGE_VERSION_MISMATCH")
        members = manifest.get("members")
        expected = {row[0]: row[2] for row in _LOCAL_NORMAL_SOURCE_MEMBERS}
        expected.update(dict(_LOCAL_NORMAL_DATA_MEMBERS))
        _local_manifest_check(type(members) is list and len(members) == len(expected) and
            manifest.get("member_count") == len(expected), "LOCAL_MANIFEST_EXACT_MEMBER_COUNT_REQUIRED")
        rows = {}
        for row in members:
            _local_manifest_check(type(row) is dict and type(row.get("member_id")) is str and
                row["member_id"] in expected and row["member_id"] not in rows,
                "LOCAL_MANIFEST_UNIQUE_SELECTED_MEMBER_REQUIRED")
            member_id = row["member_id"]
            _local_manifest_check(row.get("relative_path") == expected[member_id] and
                type(row.get("bytes")) is int and row["bytes"] >= 0 and
                type(row.get("sha256")) is str and len(row["sha256"]) == 64 and
                all(c in "0123456789abcdef" for c in row["sha256"]),
                "LOCAL_MANIFEST_MEMBER_PATH_OR_PIN_MISMATCH")
            is_source = any(item[0] == member_id for item in _LOCAL_NORMAL_SOURCE_MEMBERS)
            _local_manifest_check((row.get("classification") == "installed_source") == is_source,
                "LOCAL_MANIFEST_SOURCE_DATA_CLASSIFICATION_MISMATCH")
            if is_source:
                exports = row.get("source_export_ids")
                _local_manifest_check(type(exports) is list and
                    all(type(name) is str and name.isidentifier() for name in exports) and
                    len(exports) == len(set(exports)), "LOCAL_MANIFEST_PUBLIC_EXPORT_LIST_REQUIRED")
            rows[member_id] = row
        _local_manifest_check(set(rows) == set(expected), "LOCAL_MANIFEST_EXACT_MEMBERS_REQUIRED")
        # Verify every explicitly named member before importing application code.
        for member_id, relative in expected.items():
            path = (root / relative).resolve()
            _local_manifest_check(path.is_relative_to(root), "LOCAL_MANIFEST_MEMBER_OUTSIDE_INSTALLATION")
            original = path.read_bytes()
            row = rows[member_id]
            _local_manifest_check(len(original) == row["bytes"] and
                hashlib.sha256(original).hexdigest() == row["sha256"],
                "LOCAL_MANIFEST_MEMBER_BYTES_MISMATCH:" + member_id)
        _local_manifest_check(_local_metadata.version("jsonschema") == jsonschema_version,
            "LOCAL_MANIFEST_APPROVED_JSONSCHEMA_VERSION_MISMATCH")
        self._root = root
        self._manifest_sha256 = manifest_sha256
        self._package_version = package_version
        self._members = rows
        self._modules = {logical: (member_id, relative)
            for member_id, logical, relative in _LOCAL_NORMAL_SOURCE_MEMBERS}
        self._namespace_paths = {
            "docs": root / "mas_source_c_static_consumer/root_source_family_copy_r1/docs",
            "docs.framework": root / "mas_source_c_static_consumer/root_source_family_copy_r1/docs/framework",
        }
        self._check_cached_installation_origins()
        # Normal installation search roots, kept for normal dependent imports.
        # This does not install a custom finder, replace sys.modules or reload code.
        for path in (root / "mas_source_c_static_consumer/root_source_family_copy_r1", root):
            text = str(path)
            if text not in sys.path:
                sys.path.insert(0, text)
        _local_importlib.invalidate_caches()

    def _check_module_origin(self, logical_name, module):
        _local_manifest_check(isinstance(module, ModuleType), "LOCAL_INSTALLED_MODULE_REQUIRED")
        if logical_name in self._namespace_paths:
            paths = tuple(_LocalPath(item).resolve() for item in getattr(module, "__path__", ()))
            _local_manifest_check(paths == (self._namespace_paths[logical_name].resolve(),),
                "LOCAL_INSTALLED_NAMESPACE_PATH_CONFLICT:" + logical_name)
        else:
            relative = self._modules[logical_name][1]
            filename = getattr(module, "__file__", None)
            _local_manifest_check(type(filename) is str and
                _LocalPath(filename).resolve() == (self._root / relative).resolve(),
                "LOCAL_INSTALLED_MODULE_PATH_CONFLICT:" + logical_name)
            if relative.endswith("/__init__.py"):
                paths = tuple(_LocalPath(item).resolve() for item in getattr(module, "__path__", ()))
                _local_manifest_check(paths == ((self._root / relative).parent.resolve(),),
                    "LOCAL_INSTALLED_PACKAGE_PATH_CONFLICT:" + logical_name)

    def _check_cached_installation_origins(self):
        # Finite installed package names only. No frame, globals, Code, arbitrary
        # runtime-module inventory, or original-object seal inspection.
        for logical_name in tuple(self._modules) + tuple(self._namespace_paths):
            module = sys.modules.get(logical_name)
            if module is not None:
                self._check_module_origin(logical_name, module)

    def import_module(self, logical_name: str) -> ModuleType:
        _local_manifest_check(type(logical_name) is str and logical_name in self._modules,
            "LOCAL_MANIFEST_DECLARED_MODULE_REQUIRED")
        self._check_cached_installation_origins()
        module = _local_importlib.import_module(logical_name)
        self._check_module_origin(logical_name, module)
        return module

    def load_public_export(self, logical_name: str, export_name: str):
        _local_manifest_check(type(logical_name) is str and logical_name in self._modules,
            "LOCAL_MANIFEST_DECLARED_MODULE_REQUIRED")
        member_id = self._modules[logical_name][0]
        _local_manifest_check(type(export_name) is str and not export_name.startswith("_") and
            export_name in self._members[member_id]["source_export_ids"],
            "LOCAL_MANIFEST_DECLARED_PUBLIC_EXPORT_REQUIRED")
        module = self.import_module(logical_name)
        try:
            return getattr(module, export_name)
        except AttributeError as original:
            raise LocalInstalledManifestError("LOCAL_INSTALLED_PUBLIC_EXPORT_MISSING:" + export_name) from original

    @property
    def manifest_sha256(self) -> str:
        return self._manifest_sha256

    @property
    def package_version(self) -> str:
        return self._package_version
