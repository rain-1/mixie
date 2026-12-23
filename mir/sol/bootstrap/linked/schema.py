"""Packed MIR field order from Rattle's compiler/mir/src for 178810e5606b0129."""

# Enum variants are in numeric tag order. Each field is a wire type.
ENUMS = {
    "Entry": "Start; Resume Place u32 u32",
    "IntTy": "U8; U16; U32; U64; U128; I8; I16; I32; I64; I128",
    "Format": "Binary32; Binary64",
    "Ty": "Unit; Bool; Usize; Isize; RawPointer; NonNull; Int IntTy; Float Format; MaybeNan Format; Term u32",
    "Term": """Type Ty; FixedArray Ty u64; FixedSimd Ty u32; MaybeUninit Ty; Named id *u32;
        Const u64; Array u32 u32; Simd u32 u32; Impl id *u32; Part u32 u32; Apply u32 *u32""",
    "Operand": "Copy u32; Constant Ty u64; WideConstant Ty u128",
    "Projection": "Field u32 u32; Element Operand; Further Operand; Unaligned",
    "GenericArg": "Known u32; FromTable Operand; TablePart Operand u32",
    "FunctionRef": "Function id *GenericArg; Method GenericArg id u32 *GenericArg; Indirect Operand; IndirectC Operand",
    "Rvalue": """Operand Operand; Unary UnaryOp Ty Operand; Binary BinaryOp Ty Operand Operand;
        MulAdd Mode Ty Operand Operand Operand; Cast Ty Ty Operand; TruncatingCast Ty Ty Operand;
        SaturatingCast Ty Ty Operand; BitCast Ty Ty Operand; RoundingCast Mode Ty Ty Operand;
        ChooseBits Format Operand; Construct Ty u32 *Operand; Extract Operand u32 u32; VariantOf Operand;
        Load Place; AddressOf Place; VariantAt Place; SizeOf Ty; AlignOf Ty; SizeFrom GenericArg;
        AlignFrom GenericArg; ConstValue u32; IsSame GenericArg GenericArg; FunctionPointer FunctionRef;
        CFunctionPointer id; TablePointer u32; StaticPointer id; ThreadLocalPointer id; Intrinsic Intrinsic *Operand""",
    "Mask": "TrueLanes Operand; TopBits Operand; SetBits Operand; FirstLanes Operand",
    "VectorOp": """EachLane Rvalue; AllOnesIf Rvalue; LaneIndices; Select Mask Operand Operand;
        Fold BinaryOp Operand Operand; GetLane Operand Operand; SetLane Operand Operand Operand;
        Shuffle Operand Operand *u32; ShuffleBy Operand Operand Operand; Swizzle ?u32 Operand Operand;
        ToBools Mask; ToBitmask Operand; FromArray Operand; ToArray Operand; Reinterpret Operand;
        MaskedLoad Mask Operand Operand; Gather Mask Operand Operand; MaskedStore Mask Operand Operand;
        Scatter Mask Operand Operand; Sha256Rounds Operand Operand; Sha256Schedule Operand""",
    "AbortKind": "UserAbort; StackOverflow; HeapOverflow; TypeOverflow; TableOverflow",
    "Statement": """Assign u32 Rvalue; Store Place Operand; Vector u32 VectorOp; Bulk u32 BulkOp *Operand;
        Call u32 FunctionRef *Operand; ReadConstant u32 GenericArg id u32; WithStorage u32 Ty *Statement;
        WithWitness Operand id *Term *Ty *Statement; Cond Operand *Statement *Statement;
        Switch Operand *Arm *Statement; Block *Statement; Loop *Statement; Exit u32; Return Operand;
        Label u32; Abort AbortKind; Unreachable""",
    "ImplConstant": "InStatic id; Forwarded u32 id u32; ConstParameter u32",
    "Declaration": "Type TypeDefinition; Impl Impl; ThreadLocal ThreadLocal; Static Static",
    "Constant": """Scalar Ty u128; Aggregate Ty u32 =Constant; Function id *u32; Table u32;
        Static id u64; Repeat Ty u64 +Constant""",
    "Mode": "Strict; Wrapping; Saturating; AnyNan",
    "Rounding": "TowardZero; TowardNegative; TowardPositive; TiesAway; TiesEven",
    "UnaryOp": """Neg; Not; Abs Mode; LeadingZeros; TrailingZeros; CountOnes; SwapBytes;
        ReverseBits; IsNan; Canonical; Sqrt Mode; ToWhole Mode Rounding""",
    "BinaryOp": """Add Mode; Sub Mode; Mul Mode; Div Mode; Rem Mode; Min Mode; Max Mode;
        Minimum Mode; Maximum Mode; CopySign; BitAnd; BitOr; BitXor; BitNand; Shl Mode; Shr Mode;
        RotateLeft; RotateRight; BitDeposit; BitExtract; CarrylessMul; Eq; Ne; Lt; Le; Gt; Ge; ThreeWay""",
    "WideOp": "OverflowingAdd; OverflowingSub; OverflowingMul; WideningMul; WideningCarrylessMul",
    "BulkOp": "CopyBytes; CopyNonoverlapping; FillBytes; CompareBytes",
    "Ordering": "AcquireRelease; SeqCst",
    "Intrinsic": """Wide WideOp Ty; FunnelShl; FunnelShr; Select Ty; Repeat Ty; BlackBox Ty;
        Transmute Ty Ty; Prefetch; SpinLoop; Offset; Distance; Addr; WithAddr; ExposeProvenance;
        WithExposedProvenance; MapPages; UnmapPages; AtomicLoad Ordering Ty; AtomicStore Ordering Ty;
        Swap Ordering Ty; CompareExchange Ordering Ty; Fetch BinaryOp Ordering Ty; Fence; Spawn;
        Wait; Wake; SystemCall bytes; RemapPages""",
}
ENUMS = {kind: tuple(tuple(variant.split()) for variant in variants.split(";"))
         for kind, variants in ENUMS.items()}

STRUCTS = {
    "Place": "Operand Ty *Projection",
    "Arm": "*u128 *Statement",
    "Generics": "u32 *Term",
    "Function": "Generics *Ty Ty *Ty Entry *Statement",
    "Repr": "**u32 *i64 ?IntTy u64 ?Range",
    "Range": "u64 u64",
    "TypeDefinition": "Generics **Ty Repr bool",
    "Method": "id *u32",
    "Impl": "id Generics *u32 *ImplConstant *Method",
    "ThreadLocal": "*Term Ty",
    "Static": "id *Term Ty Constant bool",
}
STRUCTS = {kind: tuple(fields.split()) for kind, fields in STRUCTS.items()}
