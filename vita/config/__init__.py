from .dataset_config import *

# GO2 Robot Dataset Collections
GO2SimpleMovementDatasets = [GO2SimpleMovementDataset]
GO2SelfIdentificationDatasets = [GO2SelfIdentificationDataset]
GO2PredefinedActionDatasets = [GO2PredefinedActionDataset]
GO2CasualConversationDatasets = [GO2CasualConversationDataset]
GO2NegativeActionsDatasets = [GO2NegativeActionsDataset]
GO2UnclearDatasets = [GO2UnclearDataset]

# Combined GO2 datasets for comprehensive training
GO2AllDatasets = [
    GO2SimpleMovementDataset,
    GO2SelfIdentificationDataset,
    GO2PredefinedActionDataset,
    GO2CasualConversationDataset,
    GO2NegativeActionsDataset,
    GO2UnclearDataset
]

DataConfig = {
    "go2_simple_movement": GO2SimpleMovementDatasets,
    "go2_self_identification": GO2SelfIdentificationDatasets,
    "go2_predefined_action": GO2PredefinedActionDatasets,
    "go2_casual_conversation": GO2CasualConversationDatasets,
    "go2_negative_actions": GO2NegativeActionsDatasets,
    "go2_unclear": GO2UnclearDatasets,
    "go2_all": GO2AllDatasets,  # Combined training with all six datasets
}

NoPatchSets = ["khair", "jester"]
