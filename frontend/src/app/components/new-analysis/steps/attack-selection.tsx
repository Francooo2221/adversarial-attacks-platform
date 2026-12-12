import { ATTACK_TYPE_LABELS, defaultAttackParams, isAttackParamValid } from "../constants";
import { AttackProps } from "../types";
import { Select, SelectContent, SelectGroup, SelectItem, SelectLabel, SelectTrigger, SelectValue } from "../../ui/select";
import { Button } from "../../ui/button";
import { Input } from "../../ui/input";
import { Label } from "../../ui/label";

export function AttackSelection({ selectedAttack, attacks, onAttackChange, attackParams = {}, onAttackParamsChange }: AttackProps) {
  const attackTypeKeys = Object.keys(ATTACK_TYPE_LABELS) as Array<keyof typeof ATTACK_TYPE_LABELS>;
  const activeAttack = attacks.find((attack) => attack.id === selectedAttack);
  const paramSpecs = activeAttack?.params ?? [];

  const handleParamChange = (key: string, rawValue: string) => {
    onAttackParamsChange?.({ ...attackParams, [key]: rawValue === "" ? NaN : Number(rawValue) });
  };

  return (
    <div className="space-y-4">
      <Select value={selectedAttack} onValueChange={onAttackChange}>
        <SelectTrigger>
          <SelectValue placeholder="Wybierz atak..." />
        </SelectTrigger>
        <SelectContent>
          {attackTypeKeys.map((type) => (
            <SelectGroup key={type}>
              <SelectLabel className="text-sm font-semibold text-gray-500">{ATTACK_TYPE_LABELS[type]}</SelectLabel>
              {attacks
                .filter((attack) => attack.type === type)
                .map((attack) => (
                  <SelectItem key={attack.id} value={attack.id}>
                    {attack.name}
                  </SelectItem>
                ))}
            </SelectGroup>
          ))}
        </SelectContent>
      </Select>

      {activeAttack && (
        <div className="mt-4 p-4 border rounded-lg bg-blue-50">
          <p className="text-sm text-blue-700">
            Wybrany atak: <span className="font-semibold">{activeAttack.name}</span>
          </p>
          <p className="text-xs text-blue-600 mt-1">{activeAttack.description}</p>
        </div>
      )}

      {activeAttack && paramSpecs.length > 0 && onAttackParamsChange && (
        <div className="p-4 border rounded-lg bg-gray-50 space-y-4">
          <div className="flex items-center justify-between">
            <p className="text-sm font-medium">Parametry ataku</p>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => onAttackParamsChange(defaultAttackParams(activeAttack))}
            >
              Przywróć domyślne
            </Button>
          </div>
          <div className="grid grid-cols-2 gap-4">
            {paramSpecs.map((param) => {
              const value = attackParams[param.key];
              const isValid = isAttackParamValid(param, value);
              const inputId = `attack-param-${param.key}`;

              return (
                <div key={param.key} className="space-y-1">
                  <Label htmlFor={inputId}>{param.label}</Label>
                  <Input
                    id={inputId}
                    type="number"
                    min={param.min}
                    max={param.max}
                    step={param.step}
                    value={value === undefined || Number.isNaN(value) ? "" : value}
                    aria-invalid={!isValid}
                    onChange={(e) => handleParamChange(param.key, e.target.value)}
                  />
                  <p className={`text-xs ${isValid ? "text-gray-500" : "text-red-600"}`}>
                    {param.description} ({param.type === "int" ? "liczba całkowita, " : ""}zakres {param.min}–{param.max})
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
