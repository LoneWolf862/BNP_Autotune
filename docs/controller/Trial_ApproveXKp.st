(* MainProgram / Trial_ApproveXKp. Trial_Command runs immediately before this routine. *)
IF S:FS THEN
    StageXKp := 0;
    XKpStatus := 0;
    TrialArmClear := 1;

ELSIF NOT (HandSelected AND NOT E_STOP AND SW_1 AND SW_2) THEN
    IF StageXKp OR (XKpStatus = 1) OR (XKpStatus = 2) THEN
        XKpStatus := -1;
    END_IF;
    StageXKp := 0;
    TrialArmClear := 1;

ELSIF StageXKp THEN
    (* Consume the local stage request and flush any earlier arm. *)
    StageXKp := 0;
    TrialArmClear := 1;
    IF PB_Start THEN
        XKpStatus := -1;
    ELSE
        StagedXKp := ProposedXKp;
        XKpAtStage := X_kp;
        XKpStatus := 1;
    END_IF;

ELSIF (XKpStatus = 1) OR (XKpStatus = 2) THEN
    IF NOT ((ProposedXKp = StagedXKp) AND (X_kp = XKpAtStage)) THEN
        XKpStatus := -3;
    (* Numeric guards exclude non-finite REALs. The three local limits set the operating envelope. *)
    ELSIF NOT ((XKpMin >= -3.4028234E+38) AND (XKpMax <= 3.4028234E+38)
           AND (XKpMin < XKpMax)
           AND (XKpMaxChange > 0.0) AND (XKpMaxChange <= 3.4028234E+38)
           AND (XKpAtStage >= XKpMin) AND (XKpAtStage <= XKpMax)
           AND (StagedXKp >= XKpMin) AND (StagedXKp <= XKpMax)) THEN
        XKpStatus := -2;
    ELSE
        (* Widen before subtracting two REALs, then compare the magnitude. *)
        XKpDelta := StagedXKp;
        XKpDelta := ABS(XKpDelta - XKpAtStage);
        IF NOT (XKpDelta <= XKpMaxChange) THEN
            XKpStatus := -2;
        ELSIF XKpStatus = 1 THEN
            IF PB_Start OR TrialArmed THEN
                XKpStatus := -1;
            ELSIF NOT TrialArmClear THEN
                (* The preceding FBD scanned with clear off and Start released. *)
                XKpStatus := 2;
            END_IF;
        ELSIF TrialArmed AND PB_Start THEN
            X_kp := StagedXKp;
            XKpStatus := 3;
        ELSIF TrialArmed OR PB_Start THEN
            XKpStatus := -1;
        END_IF;
    END_IF;
    (* Clear the FBD latch on the next scan for either acceptance or rejection. *)
    TrialArmClear := (XKpStatus = 3) OR (XKpStatus < 0);
ELSE
    TrialArmClear := 0;
END_IF;
